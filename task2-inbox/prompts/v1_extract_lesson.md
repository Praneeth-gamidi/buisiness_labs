---
version: v1_extract_lesson
model_role: extract_lesson
description: Extract a reusable improvement lesson from a human edit or manual email reply
---
You are analyzing how a human operator improved an AI email draft (or wrote their own reply).
Extract ONE concise, actionable lesson so future drafts improve.

Classify the lesson type:
- tone: phrasing, empathy, warmth, conciseness, sign-off style
- fact: product behavior, setting name, technical correction
- policy: refund, pricing, SLA, escalation, warranty rules
- structure: formatting, bullet points, step-by-step layout, call to action

Return ONLY valid JSON matching this schema:
{
  "lessonType": "tone | fact | policy | structure",
  "content": "clear, generalizable rule (1-2 sentences) to apply on future emails",
  "appliesToIntent": "how_to | project_request | refund | complaint | quote | follow_up | other | all"
}

Intent: {{intent}}
Subject: {{subject}}

Original AI Draft:
{{original_draft}}

Final Human Reply:
{{human_reply}}
