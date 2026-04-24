Project: Automated Content Channel — Open-Higgsfield AI Pipeline
Context & purpose
This project automates short-form video content creation for a social media channel using Open-Higgsfield AI (self-hosted) as the visual production backbone, backed by the Muapi.ai API for cinematic video generation. The goal is a pipeline that runs with minimal human input and continuously improves based on performance data.
Key clarification on tooling: Open-Higgsfield is an open-source cinema studio interface built on top of Muapi.ai. There is no public Higgsfield API — all programmatic video generation goes through api.muapi.ai. The Open-Higgsfield repo (Next.js 14) can be self-hosted and extended.

Agent 1 — Trend Scout
Trigger: Daily cron, early morning (platform's peak-upload window minus 3 hours).
Goal: Identify 3–5 high-potential topics for the day.
Instructions:

Search trending topics on the target platform (YouTube Shorts / TikTok / Reels) using web search or a scraping tool.
Score each topic on: search volume signal, recency (prefer < 48h), and gap (avoid topics with 10+ similar videos already posted today).
Output a ranked JSON brief per topic: { topic, angle, target_emotion, format_suggestion, reference_videos[] }.
target_emotion must be one of: curiosity, surprise, satisfaction, nostalgia, humor — these map directly to camera preset choices in Stage 3.
Pass the top-ranked topic brief to Agent 2. Archive the rest.

Agent 2 — Script & Strategy
Model: Claude Sonnet 4.6
Goal: Produce a complete production brief from the topic brief.
Instructions:

Write a hook for the first 2 seconds. It must start with a visual or a provocative statement — never "In this video…".
Structure the script as: hook → tension/conflict → payoff → CTA (subscribe / comment prompt). Keep total voiceover under 45 seconds for Shorts/Reels, up to 90s for YouTube.
Generate a shot list with 3–6 shots. Each shot entry must specify:

subject: what is visible
camera_preset: choose from Open-Higgsfield presets (Dolly In, Crash Zoom, 360 Orbit, FPV Drone, Crane Up, Whip Pan, etc.)
duration_seconds: 3–8s per shot
image_prompt: a full Muapi-compatible text prompt (subject + lighting + style + mood)

Write the YouTube/TikTok title, description, and 10 tags. Title must be under 60 chars and contain the core keyword in the first 4 words.
Output a single structured JSON object. No prose, no markdown — pure JSON for Agent 3 to consume directly.

Quality gates (self-check before output):

Does the hook create an open loop within 2 seconds?
Is there exactly one CTA at the end?
Does each image_prompt mention lighting, camera style, and subject action?

Agent 3 — Visual Production
Tools: Muapi.ai API (api.muapi.ai), Open-Higgsfield Cinema Studio (self-hosted), image-to-video pipeline.
Goal: Produce the assembled video from the shot list JSON.
Instructions per shot:

Image generation — POST to /api/v1/generate using the image_prompt from the shot list. Preferred model: Flux Dev (detail + prompt adherence) or Nano Banana Pro (speed + 4K photorealism). Use the Cinema Studio's Virtual Lens abstraction when running through the UI: map target_emotion → lens preset (e.g. "curiosity" → Compact Anamorphic, "surprise" → Wide Angle, "nostalgia" → Super 8mm).
Animation — For each generated image, POST to /api/v1/generate_wan_ai_effects with:

image_url: the hosted URL returned from step 1
name: the camera_preset from the shot list
aspect_ratio: target platform ratio (9:16 for Shorts/TikTok/Reels, 16:9 for YouTube)
resolution: 720p for iteration, 1080p for final
duration: as specified in shot list

Polling — GET /api/v1/predictions/{request_id}/result every 500ms until status === "completed". On failure, retry once with a simplified prompt before erroring out.
Assembly — Concatenate clips in shot order using ffmpeg or a stitching tool. Add voiceover audio (TTS from script) and background music (royalty-free). Apply fade transitions between shots (0.3s).
Thumbnail — Generate a separate image using Ideogram v2 (for text overlay support) with the video title embedded. Export at 1280×720.

Output: Final .mp4 file + thumbnail .jpg + the metadata JSON from Agent 2.

Agent 4 — Post & Schedule
Tools: Platform APIs or automation layer (n8n / Make.com).
Goal: Publish the video at optimal time with full metadata.
Instructions:

Upload to all target platforms. Use platform-specific optimal posting windows: YouTube Shorts (12–15h local), TikTok (19–21h local), Instagram Reels (11h or 19h local).
Apply metadata from Agent 2's JSON: title, description, tags, category.
Generate auto-captions from the voiceover transcript (pass to platform's caption API or use a subtitle file).
Add the thumbnail generated in Agent 3.
After upload, log the video ID, upload timestamp, and platform to the performance tracking sheet.
Do NOT post all platforms simultaneously — stagger by 30 minutes to allow for algorithm indexing.

Agent 5 — Analytics Feedback
Trigger: Weekly, or after each video crosses 1000 views.
Goal: Close the loop — improve the pipeline based on what's working.
Instructions:

Pull metrics per video: views, CTR (click-through on thumbnail), average watch time %, comments, shares, estimated revenue.
Flag any video with watch time > 60% and CTR > 6% as a "top performer."
For top performers: extract the camera_preset, target_emotion, lens_style, and hook structure from the original brief. Add these to a winning_patterns.json library.
Update Agent 1's scoring weights: topics that match winning patterns get a +20% score boost.
Update Agent 2's system prompt context: append the top 3 performing hooks verbatim as style references for the next week.
Generate a weekly summary report: videos posted, total views, top performer, revenue estimate, recommended adjustments.

Inter-agent communication style
All agent stdout (printed output, n8n log messages, status confirmations) must be ultra-terse. Think caveman: "agent1 ok. topic: cats." not "Agent 1 has successfully completed its task and identified the following high-potential topic...". Every print/log call must say only what changed and the key value. No punctuation beyond periods and colons. Never explain what you are about to do — just report what happened.

Shared conventions (all agents)

All inter-agent data passes as structured JSON, never freeform text.
Muapi API calls must include error handling: catch non-200 responses, log them, and surface a human-readable error to the operator dashboard.
Never hardcode API keys — read from environment variables.
Image prompts must always include: subject + action + lighting quality + camera style + mood adjective. Bare prompts ("a cat") will produce generic output.
Maintain a generation_log.json with every Muapi request ID, output URL, and associated video ID for traceability.
Platform-specific metadata format (aspect ratio, max title length, tag limits) is defined in a shared platform_config.json that all agents read from — never hardcode platform rules inline.

Recommended stack
LayerToolOrchestrationn8n (self-hosted) or Make.comScript agentClaude Sonnet 4.6 via Anthropic APIImage generationMuapi.ai (Flux Dev / Nano Banana Pro)Video animationMuapi.ai (/generate_wan_ai_effects)Video assemblyffmpeg (CLI or via n8n exec node)PublishingPlatform APIs via n8nAnalyticsGoogle Sheets + platform API pullsSelf-hosted studioOpen-Higgsfield (Next.js, local or VPS)
