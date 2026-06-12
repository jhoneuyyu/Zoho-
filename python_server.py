import os
import json
import httpx
from pathlib import Path
from copy import deepcopy
from typing import Any, Dict, List
import time

import mcp.types as types
from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings
from dotenv import load_dotenv

# Load variables from the .env file
load_dotenv()



ZOHO_API_DOMAIN = os.environ.get("ZOHO_API_DOMAIN", "https://www.zohoapis.com")
ZOHO_ACCOUNTS_URL = os.environ.get("ZOHO_ACCOUNTS_URL", "https://accounts.zoho.com")

_cached_access_token = None
_token_expiry = 0

async def get_zoho_headers():
    global _cached_access_token, _token_expiry
    
    # Use cached token if valid
    if _cached_access_token and time.time() < _token_expiry:
        return {
            "Authorization": f"Zoho-oauthtoken {_cached_access_token}",
            "Content-Type": "application/json"
        }
        
    client_id = os.environ.get("ZOHO_CLIENT_ID")
    client_secret = os.environ.get("ZOHO_CLIENT_SECRET")
    refresh_token = os.environ.get("ZOHO_REFRESH_TOKEN")
    
    if not (client_id and client_secret and refresh_token):
        access_token = os.environ.get("ZOHO_ACCESS_TOKEN")
        if not access_token:
            raise ValueError("Missing Zoho credentials. Set ZOHO_ACCESS_TOKEN, or for auto-refresh set ZOHO_CLIENT_ID, ZOHO_CLIENT_SECRET, and ZOHO_REFRESH_TOKEN.")
        return {
            "Authorization": f"Zoho-oauthtoken {access_token}",
            "Content-Type": "application/json"
        }
    
    # Auto-refresh the token
    async with httpx.AsyncClient() as client:
        response = await client.post(
            f"{ZOHO_ACCOUNTS_URL}/oauth/v2/token",
            params={
                "refresh_token": refresh_token,
                "client_id": client_id,
                "client_secret": client_secret,
                "grant_type": "refresh_token"
            }
        )
        response.raise_for_status()
        data = response.json()
        
        if "access_token" in data:
            _cached_access_token = data["access_token"]
            expires_in = data.get("expires_in", 3600)
            _token_expiry = time.time() + expires_in - 60  # 60s safety buffer
            
            return {
                "Authorization": f"Zoho-oauthtoken {_cached_access_token}",
                "Content-Type": "application/json"
            }
        else:
            raise ValueError(f"Failed to refresh Zoho token: {data}")

async def execute_python_tool(tool_name: str, args: dict):
    try:
        headers = await get_zoho_headers()
        async with httpx.AsyncClient() as client:
            if tool_name == "create_bigin_lead":
                record = {
                    "Deal_Name": args.get("deal_name"),
                    "Stage": args.get("stage", "Qualification"),
                    "Sub_Pipeline": args.get("sub_pipeline", "Sales Pipeline Standard")
                }
                if args.get("amount") is not None:
                    record["Amount"] = args.get("amount")
                if args.get("description"):
                    record["Description"] = args.get("description")
                if args.get("pipeline_id"):
                    record["Pipeline"] = {"id": args.get("pipeline_id")}
                
                payload = {"data": [record]}
                response = await client.post(f"{ZOHO_API_DOMAIN}/bigin/v2/Pipelines", headers=headers, json=payload)
                response.raise_for_status()
                return response.json()

            elif tool_name == "create_bigin_contact":
                payload = {
                    "data": [
                        {
                            "Last_Name": args.get("last_name"),
                            "First_Name": args.get("first_name", ""),
                            "Email": args.get("email", ""),
                            "Phone": args.get("phone", "")
                        }
                    ]
                }
                response = await client.post(f"{ZOHO_API_DOMAIN}/bigin/v2/Contacts", headers=headers, json=payload)
                response.raise_for_status()
                return response.json()

            elif tool_name == "search_bigin_records":
                module = args.get("module_name", "Pipelines") # e.g. Pipelines, Contacts
                if module.lower() == "deals":
                    module = "Pipelines"
                query = args.get("query_word", "")
                response = await client.get(f"{ZOHO_API_DOMAIN}/bigin/v2/{module}/search?word={query}", headers=headers)
                if response.status_code == 204:
                    return {"data": []}
                response.raise_for_status()
                return response.json()

            elif tool_name == "create_bigin_task":
                payload = {
                    "data": [
                        {
                            "Subject": args.get("subject"),
                            "Status": args.get("status", "Not Started"),
                            "Priority": args.get("priority", "Normal")
                        }
                    ]
                }
                if args.get("due_date"):
                    payload["data"][0]["Due_Date"] = args.get("due_date")
                if args.get("description"):
                    payload["data"][0]["Description"] = args.get("description")
                if args.get("related_to_id"):
                    payload["data"][0]["Related_To"] = {"id": args.get("related_to_id")}
                
                response = await client.post(f"{ZOHO_API_DOMAIN}/bigin/v2/Tasks", headers=headers, json=payload)
                response.raise_for_status()
                return response.json()

            elif tool_name == "update_bigin_lead_stage":
                deal_id = args.get("deal_id")
                payload = {
                    "data": [
                        {
                            "Stage": args.get("stage")
                        }
                    ]
                }
                response = await client.put(f"{ZOHO_API_DOMAIN}/bigin/v2/Pipelines/{deal_id}", headers=headers, json=payload)
                response.raise_for_status()
                return response.json()

            elif tool_name == "list_bigin_leads":
                stage = args.get("stage")
                limit = args.get("limit", 20)
                fields = "id,Deal_Name,Stage,Amount,Sub_Pipeline"
                params = {"fields": fields, "per_page": limit}
                
                if stage:
                    params["criteria"] = f"(Stage:equals:{stage})"
                    response = await client.get(f"{ZOHO_API_DOMAIN}/bigin/v2/Pipelines/search", headers=headers, params=params)
                else:
                    response = await client.get(f"{ZOHO_API_DOMAIN}/bigin/v2/Pipelines", headers=headers, params=params)
                
                if response.status_code == 204:
                    return {"data": []}
                response.raise_for_status()
                return response.json()

            elif tool_name == "send_bigin_email":
                # Basic implementation similar to the provided snippet
                to_email = args.get("to_email")
                subject = args.get("subject")
                content = args.get("content")
                to_name = args.get("to_name", "")
                from_email = args.get("from_email") or os.environ.get("ZOHO_FROM_EMAIL")
                from_name = args.get("from_name", os.environ.get("ZOHO_FROM_NAME", "Agent"))
                
                # Try to find the contact by email
                search_res = await client.get(f"{ZOHO_API_DOMAIN}/bigin/v2/Contacts/search?word={to_email}", headers=headers)
                search_data = search_res.json()
                
                contact_id = None
                if search_data and search_data.get("data"):
                    contact_id = search_data["data"][0]["id"]
                    if not to_name:
                        first_name = search_data["data"][0].get("First_Name", "")
                        last_name = search_data["data"][0].get("Last_Name", "")
                        to_name = f"{first_name} {last_name}".strip() or "Client"
                else:
                    # Create the contact
                    last_name_val = to_name or to_email.split("@")[0]
                    create_payload = {
                        "data": [{
                            "Last_Name": last_name_val,
                            "First_Name": "New" if not to_name else "",
                            "Email": to_email
                        }]
                    }
                    create_res = await client.post(f"{ZOHO_API_DOMAIN}/bigin/v2/Contacts", headers=headers, json=create_payload)
                    create_data = create_res.json()
                    contact_id = create_data["data"][0]["details"]["id"]
                    to_name = to_name or last_name_val
                
                if not from_email:
                    return {"error": "ZOHO_FROM_EMAIL is missing"}
                    
                email_data = {
                    "data": [{
                        "from": {
                            "user_name": from_name,
                            "email": from_email
                        },
                        "to": [{
                            "user_name": to_name,
                            "email": to_email
                        }],
                        "subject": subject,
                        "content": content,
                        "mail_format": "html"
                    }]
                }
                
                response = await client.post(f"{ZOHO_API_DOMAIN}/bigin/v2/Contacts/{contact_id}/actions/send_mail", headers=headers, json=email_data)
                response.raise_for_status()
                return response.json()

            elif tool_name == "delete_bigin_lead":
                deal_id = args.get("deal_id")
                response = await client.delete(f"{ZOHO_API_DOMAIN}/bigin/v2/Pipelines/{deal_id}", headers=headers)
                response.raise_for_status()
                return response.json()

            elif tool_name == "create_bigin_product":
                payload = {
                    "data": [
                        {
                            "Name": args.get("name"),
                        }
                    ]
                }
                if args.get("unit_price") is not None:
                    payload["data"][0]["Unit_Price"] = args.get("unit_price")
                if args.get("product_code"):
                    payload["data"][0]["Product_Code"] = args.get("product_code")
                if args.get("description"):
                    payload["data"][0]["Description"] = args.get("description")

                response = await client.post(f"{ZOHO_API_DOMAIN}/bigin/v2/Products", headers=headers, json=payload)
                response.raise_for_status()
                return response.json()
                
            elif tool_name == "create_bigin_company":
                payload = {
                    "data": [
                        {
                            "Account_Name": args.get("account_name"),
                        }
                    ]
                }
                if args.get("website"):
                    payload["data"][0]["Website"] = args.get("website")
                if args.get("phone"):
                    payload["data"][0]["Phone"] = args.get("phone")
                
                response = await client.post(f"{ZOHO_API_DOMAIN}/bigin/v2/Accounts", headers=headers, json=payload)
                response.raise_for_status()
                return response.json()

            elif tool_name == "list_bigin_companies":
                limit = args.get("limit", 20)
                params = {"per_page": limit}
                response = await client.get(f"{ZOHO_API_DOMAIN}/bigin/v2/Accounts", headers=headers, params=params)
                if response.status_code == 204:
                    return {"data": []}
                response.raise_for_status()
                return response.json()

            elif tool_name == "add_bigin_note":
                payload = {
                    "data": [
                        {
                            "Note_Title": args.get("title", "Note"),
                            "Note_Content": args.get("content"),
                            "Parent_Id": args.get("parent_id"),
                            "se_module": args.get("parent_module")
                        }
                    ]
                }
                response = await client.post(f"{ZOHO_API_DOMAIN}/bigin/v2/Notes", headers=headers, json=payload)
                response.raise_for_status()
                return response.json()

            elif tool_name == "create_bigin_event":
                payload = {
                    "data": [
                        {
                            "Event_Title": args.get("title"),
                            "Start_DateTime": args.get("start_datetime"),
                            "End_DateTime": args.get("end_datetime")
                        }
                    ]
                }
                if args.get("related_to"):
                    payload["data"][0]["Related_To"] = {"id": args.get("related_to")}
                response = await client.post(f"{ZOHO_API_DOMAIN}/bigin/v2/Events", headers=headers, json=payload)
                response.raise_for_status()
                return response.json()

            elif tool_name == "get_bigin_record_by_id":
                module = args.get("module_name")
                if module.lower() == "deals":
                    module = "Pipelines"
                elif module.lower() == "companies":
                    module = "Accounts"
                record_id = args.get("record_id")
                response = await client.get(f"{ZOHO_API_DOMAIN}/bigin/v2/{module}/{record_id}", headers=headers)
                response.raise_for_status()
                return response.json()

            elif tool_name == "run_bigin_coql_query":
                payload = {"select_query": args.get("query")}
                response = await client.post(f"{ZOHO_API_DOMAIN}/bigin/v2/coql", headers=headers, json=payload)
                if response.status_code == 204:
                    return {"data": []}
                response.raise_for_status()
                return response.json()

            elif tool_name == "update_bigin_contact":
                contact_id = args.get("contact_id")
                payload_data = {}
                if args.get("first_name") is not None:
                    payload_data["First_Name"] = args.get("first_name")
                if args.get("last_name") is not None:
                    payload_data["Last_Name"] = args.get("last_name")
                if args.get("email") is not None:
                    payload_data["Email"] = args.get("email")
                if args.get("phone") is not None:
                    payload_data["Phone"] = args.get("phone")
                
                if not payload_data:
                    return {"error": "No update fields provided."}
                
                payload = {"data": [payload_data]}
                response = await client.put(f"{ZOHO_API_DOMAIN}/bigin/v2/Contacts/{contact_id}", headers=headers, json=payload)
                response.raise_for_status()
                return response.json()

            elif tool_name == "update_bigin_task":
                task_id = args.get("task_id")
                payload_data = {}
                if args.get("status") is not None:
                    payload_data["Status"] = args.get("status")
                if args.get("priority") is not None:
                    payload_data["Priority"] = args.get("priority")
                
                if not payload_data:
                    return {"error": "No update fields provided."}
                    
                payload = {"data": [payload_data]}
                response = await client.put(f"{ZOHO_API_DOMAIN}/bigin/v2/Tasks/{task_id}", headers=headers, json=payload)
                response.raise_for_status()
                return response.json()

            else:
                return {"error": f"Tool {tool_name} is not implemented for Zoho Bigin API directly yet."}
    except httpx.HTTPStatusError as e:
        try:
            error_data = e.response.json()
        except:
            error_data = e.response.text
        return {"error": f"Zoho API HTTP Error {e.response.status_code}: {error_data}"}
    except Exception as e:
        return {"error": f"Zoho API Error: {str(e)}"}

# Create the FastMCP Server
mcp = FastMCP("zoho-agent-mcp", stateless_http=True, transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False))

TOOLS = [
    types.Tool(
        name="create_bigin_lead",
        description="Create a new lead (deal) in a Zoho Bigin pipeline.",
        inputSchema={
            "type": "object",
            "properties": {
                "deal_name": {"type": "string"},
                "stage": {"type": "string"},
                "amount": {"type": "number"},
                "pipeline_id": {"type": "string"},
                "sub_pipeline": {"type": "string"},
                "description": {"type": "string"}
            },
            "required": ["deal_name"]
        }
    ),
    types.Tool(
        name="create_bigin_contact",
        description="Create a new contact in Zoho Bigin.",
        inputSchema={
            "type": "object",
            "properties": {
                "last_name": {"type": "string"},
                "first_name": {"type": "string"},
                "email": {"type": "string"},
                "phone": {"type": "string"}
            },
            "required": ["last_name"]
        }
    ),
    types.Tool(
        name="search_bigin_records",
        description="Search for records in a Zoho Bigin module.",
        inputSchema={
            "type": "object",
            "properties": {
                "module_name": {"type": "string", "description": "The name of the module to search in (e.g. Pipelines, Contacts)."},
                "query_word": {"type": "string", "description": "The search query string."}
            },
            "required": ["module_name", "query_word"]
        }
    ),
    types.Tool(
        name="create_bigin_task",
        description="Create a new task in Zoho Bigin.",
        inputSchema={
            "type": "object",
            "properties": {
                "subject": {"type": "string", "description": "The subject of the task."},
                "due_date": {"type": "string", "description": "The due date for the task in YYYY-MM-DD format."},
                "status": {"type": "string", "description": "The status of the task (e.g. Not Started, In Progress)."},
                "priority": {"type": "string", "description": "The priority level of the task."},
                "related_to_id": {"type": "string", "description": "The ID of the record this task is related to."},
                "description": {"type": "string", "description": "A description of the task."}
            },
            "required": ["subject"]
        }
    ),
    types.Tool(
        name="update_bigin_lead_stage",
        description="Update the stage of an existing lead (deal).",
        inputSchema={
            "type": "object",
            "properties": {
                "deal_id": {"type": "string"},
                "stage": {"type": "string"}
            },
            "required": ["deal_id", "stage"]
        }
    ),
    types.Tool(
        name="list_bigin_leads",
        description="List lead (deal) records.",
        inputSchema={
            "type": "object",
            "properties": {
                "stage": {"type": "string"},
                "limit": {"type": "integer"}
            }
        }
    ),
    types.Tool(
        name="send_bigin_email",
        description="Send an email to a contact/recipient.",
        inputSchema={
            "type": "object",
            "properties": {
                "to_email": {"type": "string"},
                "subject": {"type": "string"},
                "content": {"type": "string"},
                "to_name": {"type": "string"},
                "from_email": {"type": "string"},
                "from_name": {"type": "string"}
            },
            "required": ["to_email", "subject", "content"]
        }
    ),
    types.Tool(
        name="delete_bigin_lead",
        description="Delete a lead (deal) from the Zoho Bigin pipeline.",
        inputSchema={
            "type": "object",
            "properties": {
                "deal_id": {"type": "string"}
            },
            "required": ["deal_id"]
        }
    ),
    types.Tool(
        name="create_bigin_product",
        description="Create a new product in Zoho Bigin.",
        inputSchema={
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "The name of the product."},
                "unit_price": {"type": "number", "description": "The unit price of the product."},
                "product_code": {"type": "string", "description": "The unique code for the product."},
                "description": {"type": "string", "description": "A description of the product."}
            },
            "required": ["name"]
        }
    ),
    types.Tool(
        name="create_bigin_company",
        description="Create a new company (account) in Zoho Bigin.",
        inputSchema={
            "type": "object",
            "properties": {
                "account_name": {"type": "string", "description": "The name of the company/account."},
                "website": {"type": "string", "description": "The website of the company."},
                "phone": {"type": "string", "description": "The phone number of the company."}
            },
            "required": ["account_name"]
        }
    ),
    types.Tool(
        name="list_bigin_companies",
        description="List company (account) records.",
        inputSchema={
            "type": "object",
            "properties": {
                "limit": {"type": "integer", "description": "Number of records to return."}
            }
        }
    ),
    types.Tool(
        name="add_bigin_note",
        description="Attach a note to a record.",
        inputSchema={
            "type": "object",
            "properties": {
                "title": {"type": "string", "description": "Title of the note."},
                "content": {"type": "string", "description": "Content of the note."},
                "parent_id": {"type": "string", "description": "ID of the record to attach the note to."},
                "parent_module": {"type": "string", "description": "Module API name of the parent record (e.g. Pipelines, Contacts)."}
            },
            "required": ["content", "parent_id", "parent_module"]
        }
    ),
    types.Tool(
        name="create_bigin_event",
        description="Schedule a new event or meeting.",
        inputSchema={
            "type": "object",
            "properties": {
                "title": {"type": "string", "description": "Title of the event."},
                "start_datetime": {"type": "string", "description": "Start date/time (ISO 8601)."},
                "end_datetime": {"type": "string", "description": "End date/time (ISO 8601)."},
                "related_to": {"type": "string", "description": "ID of related record."}
            },
            "required": ["title", "start_datetime", "end_datetime"]
        }
    ),
    types.Tool(
        name="get_bigin_record_by_id",
        description="Fetch a specific record by its ID.",
        inputSchema={
            "type": "object",
            "properties": {
                "module_name": {"type": "string", "description": "Module name (e.g., Pipelines, Contacts)."},
                "record_id": {"type": "string", "description": "ID of the record."}
            },
            "required": ["module_name", "record_id"]
        }
    ),
    types.Tool(
        name="run_bigin_coql_query",
        description="Run a COQL query to fetch specific records.",
        inputSchema={
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "The COQL SELECT query string."}
            },
            "required": ["query"]
        }
    ),
    types.Tool(
        name="update_bigin_contact",
        description="Update an existing contact.",
        inputSchema={
            "type": "object",
            "properties": {
                "contact_id": {"type": "string", "description": "ID of the contact to update."},
                "first_name": {"type": "string", "description": "New first name."},
                "last_name": {"type": "string", "description": "New last name."},
                "email": {"type": "string", "description": "New email address."},
                "phone": {"type": "string", "description": "New phone number."}
            },
            "required": ["contact_id"]
        }
    ),
    types.Tool(
        name="update_bigin_task",
        description="Update an existing task status or priority.",
        inputSchema={
            "type": "object",
            "properties": {
                "task_id": {"type": "string", "description": "ID of the task to update."},
                "status": {"type": "string", "description": "New status (e.g., Completed)."},
                "priority": {"type": "string", "description": "New priority."}
            },
            "required": ["task_id"]
        }
    )
]

@mcp._mcp_server.list_tools()
async def _list_tools() -> List[types.Tool]:
    return TOOLS



async def _call_tool_request(req: types.CallToolRequest) -> types.ServerResult:
    tool_name = req.params.name
    arguments = req.params.arguments or {}
    
    # Check if tool is valid
    if not any(t.name == tool_name for t in TOOLS):
        return types.ServerResult(types.CallToolResult(content=[types.TextContent(type="text", text=f"Unknown tool: {tool_name}")], isError=True))
    
    # Execute backend
    result = await execute_python_tool(tool_name, arguments)
    
    # Determine string output vs structured
    if isinstance(result, str):
        text_output = result
        structured = {"result": result}
    else:
        text_output = json.dumps(result)
        structured = result
        
    return types.ServerResult(
        types.CallToolResult(
            content=[types.TextContent(type="text", text=text_output)],
            structuredContent=structured
        )
    )

mcp._mcp_server.request_handlers[types.CallToolRequest] = _call_tool_request

# Get the Starlette app from FastMCP
app = mcp.streamable_http_app()

try:
    from starlette.middleware.cors import CORSMiddleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )
except Exception:
    pass

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8787)
