# Presentation Generator MCP API Documentation

## Overview
This project exposes presentation CMS operations as MCP tools through a **stdio JSON-RPC server**.

Server file:
- [mcp_stdio_server.py](/Users/surya/Desktop/projects/presentation-generator/backend/mcp_stdio_server.py)

Tool registry:
- [mcp_tools.py](/Users/surya/Desktop/projects/presentation-generator/backend/mcp_tools.py)

Core backend services used by tools:
- [service.py](/Users/surya/Desktop/projects/presentation-generator/backend/service.py)
- [app.py](/Users/surya/Desktop/projects/presentation-generator/backend/app.py)

## Transport
- Transports:
  - `stdio` (local CLI/client process mode)
  - `HTTP + SSE` (for app UIs that ask for MCP Server URL)
- Protocol: JSON-RPC 2.0
- MCP methods implemented:
1. `initialize`
2. `tools/list`
3. `tools/call`

HTTP/SSE endpoints:
- `GET /sse` -> opens SSE stream and returns message endpoint URI
- `POST /messages?session_id=...` -> sends JSON-RPC request, response is delivered on SSE stream

## Authentication
Tools require a token.

- Default token: `dev-token`
- Pass token in `tools/call` params:
```json
{
  "method": "tools/call",
  "params": {
    "name": "createDeck",
    "token": "dev-token",
    "arguments": { ... }
  }
}
```

Workspace scoping:
- Default workspace: `ws_demo`
- Most tools expect `workspaceId` or operate on entities already in that workspace.

## Running the MCP server
From repo root:
```bash
cd backend
python3 mcp_stdio_server.py
```

To run MCP over HTTP/SSE (same backend app):
```bash
cd backend
python3 app.py
```
Then MCP URL is:
- `http://localhost:8000/sse`

Optional env vars:
- `PRESENTATION_API_TOKEN` (default: `dev-token`)
- `DEFAULT_WORKSPACE_ID` (default: `ws_demo`)
- `PRESENTATION_DB_PATH` (default: `backend/presentation_cms.db`)

## "New App" Form Values (URL-based MCP clients)
If a client asks for MCP Server URL (like your screenshot), use:
- `MCP Server URL`: `http://localhost:8000/sse`
- `Authentication`: `No Auth` (for local/dev)

Notes:
- This URL mode is different from `stdio`.
- For remote access, expose your backend over HTTPS and use `https://<your-domain>/sse`.
- In production, add stronger auth/token enforcement before public exposure.

## JSON-RPC Request/Response Shape
Request:
```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "tools/call",
  "params": {
    "name": "createDeck",
    "token": "dev-token",
    "arguments": {
      "workspaceId": "ws_demo",
      "title": "My Deck"
    }
  }
}
```

Successful JSON-RPC wrapper response:
```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "{\"success\":true,\"data\":{...},\"error\":null,\"meta\":{...}}"
      }
    ]
  }
}
```

Tool-level envelope inside `content[0].text`:
```json
{
  "success": true,
  "data": {},
  "error": null,
  "meta": {
    "timestamp": "ISO-8601",
    "requestId": "mcp_*"
  }
}
```

Error envelope:
```json
{
  "success": false,
  "data": null,
  "error": {
    "code": "ERROR_CODE",
    "message": "Human-readable message",
    "details": {}
  },
  "meta": {
    "timestamp": "ISO-8601",
    "requestId": "mcp_*"
  }
}
```

## Tool Catalog
Versioning:
- All tools are `v1`.

### 1. `createDeck` (v1)
Creates a deck.

Input:
```json
{
  "workspaceId": "ws_demo",
  "title": "Deck title",
  "description": "Optional",
  "templateId": "optional",
  "themeId": "optional",
  "idempotencyKey": "optional"
}
```

Output data: full deck object.

### 2. `createSlide` (v1)
Creates a slide in a deck.

Input:
```json
{
  "deckId": "deck_xxx",
  "layoutId": "title-and-content",
  "position": 1,
  "idempotencyKey": "optional"
}
```

Output data: full slide object.

### 3. `upsertBlock` (v1)
Creates or updates a block.

Create input:
```json
{
  "slideId": "sld_xxx",
  "type": "title",
  "slot": "title",
  "position": { "x": 0, "y": 0, "w": 1, "h": 1 },
  "content": { "text": "Hello" },
  "style": {},
  "animation": {
    "preset": "fade",
    "trigger": "on-enter",
    "durationMs": 500,
    "delayMs": 0
  },
  "idempotencyKey": "optional"
}
```

Update input:
```json
{
  "blockId": "blk_xxx",
  "slideId": "sld_xxx",
  "type": "text",
  "content": { "text": "Updated" }
}
```

Supported block types:
- `title`
- `text`
- `image`
- `svg`
- `card`
- `columns`
- `cta`

### 4. `upsertSvgBlock` (v1)
Creates or updates an SVG block (sanitized server-side).

Input:
```json
{
  "slideId": "sld_xxx",
  "slot": "chart",
  "svg": "<svg ...>...</svg>",
  "style": {},
  "animation": {
    "preset": "scale",
    "trigger": "on-enter",
    "durationMs": 700,
    "delayMs": 0
  },
  "idempotencyKey": "optional"
}
```

Optional update:
- include `blockId` to update existing block.

### 5. `setBlockAnimation` (v1)
Sets animation on a block.

Input:
```json
{
  "blockId": "blk_xxx",
  "preset": "stagger-cards",
  "trigger": "on-enter",
  "durationMs": 900,
  "delayMs": 0,
  "idempotencyKey": "optional"
}
```

Allowed presets:
- `fade`
- `slide`
- `scale`
- `sequence`
- `stagger-cards`

Allowed triggers:
- `on-enter`
- `on-click`
- `manual`

### 6. `setDeckTheme` (v1)
Assigns a theme ID to a deck.

Input:
```json
{
  "deckId": "deck_xxx",
  "themeId": "theme_market_dark",
  "idempotencyKey": "optional"
}
```

Output data: full deck object.

### 7. `publishDeck` (v1)
Publishes a deck and creates/returns share token.

Input:
```json
{
  "deckId": "deck_xxx",
  "idempotencyKey": "optional"
}
```

Output data:
```json
{
  "deckId": "deck_xxx",
  "status": "published",
  "shareToken": "share_xxx"
}
```

### 8. `generateDeckFromWorkflow` (v1)
Generates deck from slot-based workflow JSON.

Input:
```json
{
  "workspaceId": "ws_demo",
  "workflow": {
    "deckMeta": {
      "title": "Intraday Trading Playbook",
      "audience": "Retail trader",
      "tone": "Practical"
    },
    "templateId": "tpl_trading_01",
    "slides": [
      {
        "layout": "title-and-content",
        "slots": {
          "title": "Intraday Trading Playbook",
          "body": "A structured framework for execution."
        }
      }
    ],
    "rules": {
      "maxSlides": 12,
      "svgPolicy": "sanitized-only"
    }
  },
  "publish": true,
  "idempotencyKey": "optional"
}
```

Output data:
```json
{
  "workflowRunId": "wfr_xxx",
  "deckId": "deck_xxx",
  "slideCount": 5,
  "shareToken": "share_xxx"
}
```

## Slide Generation Guidelines (For LLMs)
Use these rules when generating decks through MCP tools so slides are presentation-grade for large audiences.

### 1. Content Quality Rules
1. Every slide must have one clear takeaway.
2. Avoid generic filler text. Use specific examples and concrete outcomes.
3. Keep body text concise:
- target: 18-35 words for `title-and-content`
- target: 10-20 words per `card` description
4. Use audience-aware language:
- executive audience: business impact + decisions
- engineering audience: architecture + tradeoffs + implementation detail
5. Do not display internal layout IDs (`title-and-content`, etc.) as visible slide text.

### 2. Narrative Structure Rules (Recommended for 15-30 slide decks)
1. `Slides 1-3`: context, agenda, desired outcomes.
2. `Slides 4-12`: core concepts with examples.
3. `Slides 13-18`: applied workflows, case studies, failure modes.
4. `Slides 19+`: implementation plan, recap, action items.

### 3. Animation Rules (Meaningful, Not Decorative)
Animations should reinforce understanding, not distract.

Use animation to:
- reveal sequence/order,
- show flow between components,
- highlight change over time,
- emphasize one critical data point.

Avoid:
- random or constant movement on every element,
- too many simultaneous animations,
- rapid flashing/high-frequency motion.

Recommended timing:
- slide entry animations: `600-1100ms`
- stagger delay between related items: `80-180ms`
- continuous SVG loops: `2.5-8s`, smooth easing.

Recommended presets by block type:
- `title`: `fade`
- `text`: `slide` or `fade`
- `card` groups: `stagger-cards`
- `svg`: `scale` on entry + internal SVG animation for concept dynamics.

### 4. SVG Guidelines (Concept-Accurate Visuals)
Each slide’s SVG should be concept-specific. Do not reuse one generic chart across the whole deck.

Examples of concept-to-SVG mapping:
- Token prediction: probability bars + moving confidence marker.
- Attention: matrix/grid heatmap + shifting highlight.
- RAG: query -> retriever -> docs -> answer pipeline flow.
- Tool calling: agent -> tools -> backend sequence diagram.
- Guardrails: multi-stage validation pipeline.

SVG quality constraints:
1. Always include `viewBox`.
2. Keep contrast high for dark themes.
3. Use readable text labels inside the SVG.
4. Keep SVG markup reasonably compact (avoid excessive path complexity).
5. Use semantic grouping (`<g>`) for maintainability.

### 5. Fully Functional SVG Animation Pattern
The backend sanitizer blocks scripts and unsafe refs, but allows safe SVG animation tags. Prefer:
- `<animate>`
- `<animateTransform>`
- `<animateMotion>` (if needed)

Avoid:
- `<script>`
- inline event handlers (`onload`, `onclick`, etc.)
- external references (`href=\"http...\"`, `xlink:href=\"http...\"`)

Minimal safe animated SVG example:
```xml
<svg viewBox="0 0 420 180" xmlns="http://www.w3.org/2000/svg">
  <rect width="420" height="180" rx="16" fill="#0F172A"/>
  <text x="20" y="32" fill="#E2E8F0" font-size="18">RAG Flow</text>

  <rect x="24" y="76" width="76" height="38" rx="8" fill="#22D3EE"/>
  <rect x="132" y="76" width="96" height="38" rx="8" fill="#34D399"/>
  <rect x="262" y="76" width="70" height="38" rx="8" fill="#FBBF24"/>
  <rect x="348" y="76" width="50" height="38" rx="8" fill="#F472B6"/>

  <path d="M100 95 L132 95 M228 95 L262 95 M332 95 L348 95" stroke="#94A3B8" stroke-width="3"/>
  <circle cx="100" cy="95" r="4" fill="#FFFFFF">
    <animate attributeName="cx" values="100;348;100" dur="3s" repeatCount="indefinite"/>
  </circle>
</svg>
```

### 6. MCP Workflow Best Practice (Deck Build Order)
For highest quality results, call tools in this order:
1. `createDeck`
2. `createSlide` (all slides first)
3. `upsertBlock` for titles/body/cards
4. `upsertSvgBlock` with concept-specific SVG per slide
5. `setBlockAnimation` for selective emphasis
6. `setDeckTheme`
7. `publishDeck`

### 7. Presentation QA Checklist (Before Publish)
Ensure all are true:
- Every slide has a clear message and no placeholder text.
- SVG visuals are unique and relevant to slide concept.
- Motion is smooth and intentional (no visual noise).
- Text is readable in fullscreen and on projectors.
- No internal metadata labels are visible in presentation view.
- `publishDeck` returns a share token and deck renders correctly.

## Intraday Trading Example Calls

### Step 1: initialize
```json
{"jsonrpc":"2.0","id":1,"method":"initialize","params":{}}
```

### Step 2: list tools
```json
{"jsonrpc":"2.0","id":2,"method":"tools/list","params":{}}
```

### Step 3: generate deck
```json
{
  "jsonrpc":"2.0",
  "id":3,
  "method":"tools/call",
  "params":{
    "name":"generateDeckFromWorkflow",
    "token":"dev-token",
    "arguments":{
      "workspaceId":"ws_demo",
      "workflow":{
        "deckMeta":{"title":"Intraday Trading Playbook","audience":"Retail trader"},
        "slides":[
          {
            "layout":"title-and-content",
            "slots":{"title":"Intraday Trading","body":"Risk-first setup."}
          }
        ]
      },
      "publish":true,
      "idempotencyKey":"intraday-v1"
    }
  }
}
```

### Step 4: set theme
```json
{
  "jsonrpc":"2.0",
  "id":4,
  "method":"tools/call",
  "params":{
    "name":"setDeckTheme",
    "token":"dev-token",
    "arguments":{
      "deckId":"deck_xxx",
      "themeId":"theme_market_dark",
      "idempotencyKey":"intraday-theme-v1"
    }
  }
}
```

## Error Codes
Implemented service codes include:
- `VALIDATION_ERROR`
- `INVALID_INPUT`
- `UNAUTHORIZED`
- `FORBIDDEN`
- `NOT_FOUND`
- `CONFLICT`
- `INTERNAL_SERVER_ERROR`
- `DATABASE_ERROR`
- `INVALID_LAYOUT`
- `SVG_SANITIZATION_FAILED`
- `INVALID_ANIMATION_PRESET`
- `WORKSPACE_NOT_FOUND`
- `DECK_NOT_FOUND`
- `SLIDE_NOT_FOUND`
- `BLOCK_NOT_FOUND`

## Idempotency
Most mutating tools accept `idempotencyKey`.

Behavior:
- Same `idempotencyKey` + same payload => same response replay.
- Same `idempotencyKey` + different payload => `CONFLICT` error.

## Security Notes
- SVG payloads are sanitized before persistence.
- Token is mandatory for tool invocation.
- Workspace scoping is enforced.

## Quick Test Command (stdio)
```bash
cd backend
printf '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{}}\n' | python3 mcp_stdio_server.py
```

## Related Files
- [README.md](/Users/surya/Desktop/projects/presentation-generator/README.md)
- [mcp_demo_intraday.py](/Users/surya/Desktop/projects/presentation-generator/backend/mcp_demo_intraday.py)
