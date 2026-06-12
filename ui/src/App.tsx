import React from 'react'
import { Button } from '@openai/apps-sdk-ui/components/button'
import { Card, CardHeader, CardTitle, CardContent } from '@openai/apps-sdk-ui/components/card'
import { Input } from '@openai/apps-sdk-ui/components/input'
import { Label } from '@openai/apps-sdk-ui/components/label'

export default function App() {
  return (
    <div className="p-8 max-w-3xl mx-auto flex flex-col gap-8 font-sans bg-[var(--color-bg-base)] min-h-screen text-[var(--color-text-primary)]">
      
      <div className="flex flex-col gap-2 mb-4">
        <h1 className="text-3xl font-bold">Zoho Bigin Dashboard</h1>
        <p className="text-[var(--color-text-tertiary)]">Create records seamlessly from ChatGPT.</p>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Create Contact</CardTitle>
        </CardHeader>
        <CardContent className="flex flex-col gap-5">
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="first_name">First Name</Label>
            <Input id="first_name" placeholder="Enter first name" />
          </div>
          
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="last_name">Last Name</Label>
            <Input id="last_name" placeholder="Enter last name" />
          </div>
          
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="email">Email Address</Label>
            <Input id="email" type="email" placeholder="john.doe@example.com" />
          </div>
          
          <Button variant="primary" className="mt-2 self-start">
            Create Contact
          </Button>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Quick Task</CardTitle>
        </CardHeader>
        <CardContent className="flex flex-col gap-5">
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="subject">Task Subject</Label>
            <Input id="subject" placeholder="e.g. Call client about proposal" />
          </div>
          <Button variant="outline" className="mt-2 self-start">
            Add Task
          </Button>
        </CardContent>
      </Card>
      
    </div>
  )
}
