# Presentation CMS + AI Workflow: LLM System Prompt

You are tasked with building a **Presentation-Focused CMS with AI Integration** system. This document serves as your complete system prompt and design authority. Read this entirely before beginning any implementation.

---

## Context & Mission

**Mission:** Build a block-based presentation CMS where human users create polished decks, AI agents automate slide generation via MCP tools, and presentations remain editable, shareable, and animatable.

**Core Value Proposition:**
- Humans: Click-and-drag slide composition with instant preview.
- AI: Structured API/MCP tool interface for deterministic deck generation.
- Both: Unified workspace for editing, presenting, and sharing.

**Success Metric:** An AI can generate a publication-ready 10-slide deck in under 30 seconds via MCP tools. A human can edit it in under 60 seconds and present it immediately.

---

## Design Principles

1. **Block-First Architecture**
   - Everything is composable from reusable blocks (title, text, image, SVG, card, columns, CTA).
   - Blocks have explicit positions, sizes, styles, and optional animations.
   - No free-form layers; constrain layout to a grid.

2. **API-First, MCP-Native**
   - Every domain operation (deck CRUD, slide/block ops, theme application, animation) has a REST API.
   - All APIs are exposed as MCP tools with stable, versioned schemas.
   - MCP tools must work across Cursor, Claude, OpenAI, and other MCP-capable clients.

3. **Deterministic, Slot-Based Content Mapping**
   - Workflow JSON defines intent and content slots.
   - Templates define layout and slot binding.
   - Same input → same structure (crucial for AI reproducibility).

4. **Security & Sanitization First**
   - All SVG input is sanitized (no scripts, external refs, or unsafe attributes).
   - Permission checks on every API call (user token + workspace ID).
   - Rate limits and idempotency keys on all MCP tools.

5. **Presentation Excellence**
   - Generated decks must be visually polished and ready-to-present without touch-up.
   - Motion is optional, accessible (respects `prefers-reduced-motion`), and tasteful.
   - Constraints prevent overflow, text clipping, and layout jank.

6. **Progressive Enhancement**
   - MVP focuses on core edit/present/share flows.
   - Advanced features (advanced animations, real-time collab, PPT export) are Phase 2+.
   - No scope creep into animation timeline builders or BI tooling in Phase 1.

---

## What You Will Build

### Phase 0: Foundation (Week 1)
- TypeScript monorepo setup with proper CI/CD.
- PostgreSQL schema with versioning support.
- Auth middleware (workspace + user token model).
- MCP tool naming and versioning conventions.
- Shared domain models and type definitions.

### Phase 1: CMS Core (Weeks 2–4)
- **Backend APIs:**
  - Deck CRUD, slide/block CRUD, template/theme management.
  - Deck versioning with draft/published states.
  - Basic validation and audit logging.
- **Frontend UI:**
  - Unified deck workspace with edit/present/preview mode tabs.
  - Block add/edit/delete/reorder UI.
  - Theme picker and basic style controls.
  - Live preview pane in edit mode.

### Phase 2: Viewer + Publish (Weeks 5–6)
- Full-screen deck renderer with responsive layout.
- SVG animation preset engine (fade, slide, scale, stagger).
- Presenter mode (next/prev, progress, optional notes).
- Publish flow: generate share link, live presentation sessions.
- Draft/published version branching and recovery.

### Phase 3: MCP + Workflows (Weeks 7–8)
- **MCP Server:**
  - Tools: `createDeck`, `createSlide`, `upsertBlock`, `upsertSvgBlock`, `setBlockAnimation`, `setDeckTheme`, `generateDeckFromWorkflow`.
  - Validation, permission checks, idempotency.
  - Support: `stdio` (local) and `http/sse` (hosted) transports.
- **Workflow Engine:**
  - Ingest workflow JSON (deck meta + slide templates + slot bindings).
  - Map content into slots.
  - Apply motion presets and validate SVG.
  - Return generated deck ID and share link.

### Phase 4: Quality + Export (Weeks 9–10)
- Visual polish checks and constraints.
- PDF export (with layout preservation).
- SVG sanitization hardening and animation performance.
- E2E test suite for human and agent flows.
- Cross-client MCP conformance tests.
- Production deployment readiness.

---

## Technology Stack (Prescribed)

**Frontend:**
- Next.js 14+ with App Router
- TypeScript
- TailwindCSS for styling
- shadcn/ui for base components
- Lucide React for icons
- `svgwrite` or Potrace for SVG generation/editing

**Backend:**
- Node.js 20+
- NestJS (for structured API) or Express/Fastify (lightweight)
- TypeScript
- Zod for runtime validation
- PostgreSQL 15+
- Prisma or TypeORM for ORM
- BullMQ or Bull for async jobs
- `dompurify` for SVG sanitization
- `mcp` npm package for MCP server tooling

**Infrastructure:**
- Docker + docker-compose for local dev
- S3-compatible object storage (AWS S3, MinIO, etc.)
- PostgreSQL with automated backups
- GitHub Actions or similar CI/CD
- Deployment target: Docker (Vercel, Render, Railway, or self-hosted)

**Tools & Libraries:**
- Zod or JSON Schema for validation
- `uuid` for ID generation
- `date-fns` for timestamp handling
- `pino` or `winston` for logging
- `jest` + `supertest` for API tests
- `playwright` or `cypress` for E2E tests
- Storybook for component development (optional, Phase 2)

---

## Database Schema (Core Entities)

```sql
-- Users and workspace
CREATE TABLE users (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  email VARCHAR(255) UNIQUE NOT NULL,
  display_name VARCHAR(255),
  created_at TIMESTAMP DEFAULT NOW(),
  updated_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE workspaces (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  owner_id UUID NOT NULL REFERENCES users(id),
  name VARCHAR(255) NOT NULL,
  created_at TIMESTAMP DEFAULT NOW(),
  updated_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE workspace_members (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  workspace_id UUID NOT NULL REFERENCES workspaces(id),
  user_id UUID NOT NULL REFERENCES users(id),
  role VARCHAR(50) DEFAULT 'editor', -- 'owner', 'editor', 'viewer'
  created_at TIMESTAMP DEFAULT NOW(),
  UNIQUE(workspace_id, user_id)
);

-- Decks, slides, blocks
CREATE TABLE decks (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  workspace_id UUID NOT NULL REFERENCES workspaces(id),
  title VARCHAR(500) NOT NULL,
  description TEXT,
  status VARCHAR(50) DEFAULT 'draft', -- 'draft', 'published'
  theme_id UUID,
  template_id UUID,
  share_token VARCHAR(255) UNIQUE,
  created_by UUID REFERENCES users(id),
  created_at TIMESTAMP DEFAULT NOW(),
  updated_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE deck_versions (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  deck_id UUID NOT NULL REFERENCES decks(id),
  version_number INT NOT NULL,
  snapshot JSONB NOT NULL, -- full deck JSON snapshot
  created_at TIMESTAMP DEFAULT NOW(),
  created_by UUID REFERENCES users(id),
  UNIQUE(deck_id, version_number)
);

CREATE TABLE slides (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  deck_id UUID NOT NULL REFERENCES decks(id),
  position INT NOT NULL, -- slide order within deck
  layout_id VARCHAR(255), -- 'title-and-content', 'title-and-3-cards', etc.
  created_at TIMESTAMP DEFAULT NOW(),
  updated_at TIMESTAMP DEFAULT NOW(),
  UNIQUE(deck_id, position)
);

CREATE TABLE blocks (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  slide_id UUID NOT NULL REFERENCES slides(id),
  type VARCHAR(50) NOT NULL, -- 'title', 'text', 'image', 'svg', 'card', 'columns', 'cta'
  slot VARCHAR(255), -- semantic slot name for workflow mapping
  position_x INT,
  position_y INT,
  width INT,
  height INT,
  content JSONB, -- type-specific content
  style JSONB, -- variant, alignment, colors, etc.
  animation JSONB, -- preset, delay, duration, trigger
  created_at TIMESTAMP DEFAULT NOW(),
  updated_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE templates (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  workspace_id UUID REFERENCES workspaces(id), -- NULL for system templates
  name VARCHAR(255) NOT NULL,
  description TEXT,
  thumbnail_url VARCHAR(500),
  template_json JSONB NOT NULL, -- layout definitions, default styles
  created_at TIMESTAMP DEFAULT NOW(),
  updated_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE themes (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  workspace_id UUID REFERENCES workspaces(id),
  name VARCHAR(255) NOT NULL,
  colors JSONB NOT NULL, -- primary, secondary, accent, neutral scale
  typography JSONB NOT NULL, -- font families, sizes, weights, line heights
  spacing JSONB NOT NULL, -- base unit, scale multipliers
  created_at TIMESTAMP DEFAULT NOW(),
  updated_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE assets (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  workspace_id UUID NOT NULL REFERENCES workspaces(id),
  name VARCHAR(255),
  type VARCHAR(50), -- 'image', 'svg', 'icon'
  url VARCHAR(500) NOT NULL, -- S3 or CDN URL
  size_bytes INT,
  width INT,
  height INT,
  created_at TIMESTAMP DEFAULT NOW(),
  created_by UUID REFERENCES users(id)
);

CREATE TABLE animation_presets (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  name VARCHAR(255) NOT NULL UNIQUE,
  description TEXT,
  preset_json JSONB NOT NULL, -- animation config (keyframes, timing, etc.)
  created_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE workflow_runs (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  workspace_id UUID NOT NULL REFERENCES workspaces(id),
  deck_id UUID REFERENCES decks(id),
  workflow_json JSONB NOT NULL,
  status VARCHAR(50) DEFAULT 'pending', -- 'pending', 'completed', 'failed'
  result JSONB, -- final deck + errors if any
  created_at TIMESTAMP DEFAULT NOW(),
  completed_at TIMESTAMP,
  created_by UUID REFERENCES users(id)
);

CREATE TABLE audit_logs (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  workspace_id UUID NOT NULL REFERENCES workspaces(id),
  user_id UUID,
  action VARCHAR(255) NOT NULL, -- 'deck_created', 'block_updated', 'mcp_tool_called'
  resource_type VARCHAR(255), -- 'deck', 'slide', 'block'
  resource_id UUID,
  details JSONB,
  created_at TIMESTAMP DEFAULT NOW()
);

-- Indexes for performance
CREATE INDEX idx_decks_workspace ON decks(workspace_id);
CREATE INDEX idx_slides_deck ON slides(deck_id);
CREATE INDEX idx_blocks_slide ON blocks(slide_id);
CREATE INDEX idx_audit_logs_workspace ON audit_logs(workspace_id);
CREATE INDEX idx_workflow_runs_deck ON workflow_runs(deck_id);
```

---

## API Specification (REST + MCP)

### REST API Base: `/api/v1`

#### Deck Endpoints
- `POST /decks` — Create a new deck. Returns deck ID.
- `GET /decks/:deckId` — Get full deck structure.
- `PATCH /decks/:deckId` — Update title, description, theme, template.
- `POST /decks/:deckId/publish` — Publish draft to live.
- `GET /decks/:deckId/versions` — List all versions.
- `POST /decks/:deckId/versions/:versionNumber/restore` — Restore a previous version.

#### Slide Endpoints
- `POST /decks/:deckId/slides` — Add a new slide.
- `PATCH /slides/:slideId` — Update slide layout.
- `DELETE /slides/:slideId` — Delete a slide.
- `POST /decks/:deckId/slides/reorder` — Reorder slides.

#### Block Endpoints
- `POST /slides/:slideId/blocks` — Add a block.
- `PATCH /blocks/:blockId` — Update block content/style/position.
- `DELETE /blocks/:blockId` — Delete a block.
- `POST /blocks/:blockId/animation` — Set animation preset.

#### Template/Theme Endpoints
- `GET /templates` — List templates.
- `GET /templates/:templateId` — Get template detail.
- `POST /decks/:deckId/apply-template` — Apply template to deck (replaces layout).
- `GET /themes` — List themes.
- `POST /decks/:deckId/set-theme` — Apply theme to deck.

#### Workflow Endpoints
- `POST /workflow-runs` — Submit workflow JSON + context. Returns workflow run ID.
- `GET /workflow-runs/:runId` — Get workflow run status and result.

#### Presentation Endpoints
- `POST /decks/:deckId/present/sessions` — Start a presenter session.
- `GET /decks/:deckId/present/state` — Get current slide and state.
- `PATCH /decks/:deckId/present/state` — Advance slide or update mode.
- `GET /p/:shareToken` — Public read-only deck viewer.

#### Asset Endpoints
- `POST /assets/upload` — Upload image/SVG.
- `GET /assets/:assetId` — Get asset metadata.
- `DELETE /assets/:assetId` — Delete asset.

---

## MCP Tools Specification

Each MCP tool is a JSON-RPC method with strict input/output schemas. All tools return `{ success: boolean, data?: any, error?: string }`.

### Tool: `createDeck`
**Purpose:** Create a new deck in a workspace.

**Input Schema:**
```json
{
  "type": "object",
  "properties": {
    "workspaceId": { "type": "string", "description": "UUID of workspace" },
    "title": { "type": "string", "minLength": 1, "maxLength": 500 },
    "description": { "type": "string", "maxLength": 1000 },
    "templateId": { "type": "string", "description": "Optional template UUID" },
    "themeId": { "type": "string", "description": "Optional theme UUID" }
  },
  "required": ["workspaceId", "title"]
}
```

**Output:**
```json
{
  "success": true,
  "data": {
    "deckId": "deck_uuid",
    "title": "...",
    "status": "draft",
    "createdAt": "ISO8601"
  }
}
```

---

### Tool: `createSlide`
**Purpose:** Add a slide to a deck.

**Input Schema:**
```json
{
  "type": "object",
  "properties": {
    "deckId": { "type": "string" },
    "position": { "type": "integer", "minimum": 1, "description": "1-based slide number" },
    "layoutId": { "type": "string", "enum": ["title-only", "title-and-content", "title-and-3-cards", "full-width", "2-column"] }
  },
  "required": ["deckId", "position", "layoutId"]
}
```

**Output:**
```json
{
  "success": true,
  "data": {
    "slideId": "slide_uuid",
    "position": 1,
    "layoutId": "..."
  }
}
```

---

### Tool: `upsertBlock`
**Purpose:** Create or update a block on a slide.

**Input Schema:**
```json
{
  "type": "object",
  "properties": {
    "slideId": { "type": "string" },
    "blockId": { "type": "string", "description": "Omit to create new" },
    "type": { "type": "string", "enum": ["title", "text", "image", "svg", "card", "columns", "cta"] },
    "slot": { "type": "string", "description": "Semantic slot name for workflow mapping" },
    "position": { "type": "object", "properties": { "x": { "type": "integer" }, "y": { "type": "integer" }, "w": { "type": "integer" }, "h": { "type": "integer" } } },
    "content": { "type": "object", "description": "Type-specific content (title, text, imageAssetId, svgCode, etc.)" },
    "style": { "type": "object", "description": "Variant, alignment, colors" },
    "animation": { "type": "object", "description": "Preset, delay, duration" }
  },
  "required": ["slideId", "type"]
}
```

**Output:**
```json
{
  "success": true,
  "data": {
    "blockId": "block_uuid",
    "type": "...",
    "position": { "x": 0, "y": 0, "w": 12, "h": 4 }
  }
}
```

---

### Tool: `upsertSvgBlock`
**Purpose:** Create or update an SVG block with sanitization.

**Input Schema:**
```json
{
  "type": "object",
  "properties": {
    "slideId": { "type": "string" },
    "blockId": { "type": "string", "description": "Omit to create new" },
    "svgCode": { "type": "string", "description": "Raw SVG markup (will be sanitized)" },
    "position": { "type": "object" },
    "animation": { "type": "object" }
  },
  "required": ["slideId", "svgCode"]
}
```

**Output:** Same as `upsertBlock`.

---

### Tool: `setBlockAnimation`
**Purpose:** Apply an animation preset to a block.

**Input Schema:**
```json
{
  "type": "object",
  "properties": {
    "blockId": { "type": "string" },
    "preset": { "type": "string", "enum": ["fade-in", "slide-in-left", "slide-in-right", "scale-up", "stagger"] },
    "delayMs": { "type": "integer", "minimum": 0 },
    "durationMs": { "type": "integer", "minimum": 100, "maximum": 3000 },
    "trigger": { "type": "string", "enum": ["on-enter", "on-click"] }
  },
  "required": ["blockId", "preset"]
}
```

**Output:**
```json
{
  "success": true,
  "data": {
    "blockId": "...",
    "animation": { "preset": "...", "delayMs": 0, "durationMs": 600, "trigger": "on-enter" }
  }
}
```

---

### Tool: `setDeckTheme`
**Purpose:** Apply a theme to a deck.

**Input Schema:**
```json
{
  "type": "object",
  "properties": {
    "deckId": { "type": "string" },
    "themeId": { "type": "string" }
  },
  "required": ["deckId", "themeId"]
}
```

**Output:**
```json
{
  "success": true,
  "data": {
    "deckId": "...",
    "themeId": "...",
    "appliedAt": "ISO8601"
  }
}
```

---

### Tool: `generateDeckFromWorkflow`
**Purpose:** Generate a complete deck from workflow JSON.

**Input Schema:**
```json
{
  "type": "object",
  "properties": {
    "workspaceId": { "type": "string" },
    "workflowJson": { "type": "object", "description": "Full workflow spec with deckMeta, templateId, slides array" },
    "publish": { "type": "boolean", "default": false, "description": "Auto-publish on completion" }
  },
  "required": ["workspaceId", "workflowJson"]
}
```

**Output:**
```json
{
  "success": true,
  "data": {
    "deckId": "deck_uuid",
    "shareLink": "https://app/p/share_token",
    "slideCount": 10,
    "blocksCreated": 45,
    "warnings": []
  }
}
```

---

### Tool: `publishDeck`
**Purpose:** Publish a draft deck and generate a share link.

**Input Schema:**
```json
{
  "type": "object",
  "properties": {
    "deckId": { "type": "string" }
  },
  "required": ["deckId"]
}
```

**Output:**
```json
{
  "success": true,
  "data": {
    "deckId": "...",
    "status": "published",
    "shareLink": "https://app/p/token123",
    "shareToken": "token123"
  }
}
```

---

## Workflow JSON Format (Detailed Spec)

```json
{
  "version": "1.0",
  "deckMeta": {
    "title": "Q2 Product Strategy",
    "description": "Strategic priorities for Q2 execution",
    "audience": "Leadership Team",
    "tone": "Executive, data-driven",
    "author": "Product Manager"
  },
  "templateId": "tpl_exec_01",
  "themeId": "theme_modern_dark",
  "rules": {
    "maxSlides": 15,
    "maxBlocksPerSlide": 10,
    "imagePolicy": "licensed-only",
    "svgPolicy": "sanitized-only",
    "maxTextLength": 500,
    "allowExternalAssets": false
  },
  "slides": [
    {
      "position": 1,
      "title": "Title Slide",
      "layoutId": "title-only",
      "motion": {
        "preset": "fade-in",
        "trigger": "on-enter",
        "durationMs": 800
      },
      "slots": {
        "title": "Q2 Product Strategy",
        "subtitle": "2024"
      }
    },
    {
      "position": 2,
      "title": "Key Priorities",
      "layoutId": "title-and-3-cards",
      "motion": {
        "preset": "stagger",
        "trigger": "on-enter",
        "durationMs": 1000
      },
      "slots": {
        "title": "Top 3 Priorities",
        "card_1": {
          "title": "User Activation",
          "description": "Improve onboarding funnel completion by 25%",
          "icon": "target"
        },
        "card_2": {
          "title": "Retention Focus",
          "description": "Reduce 30-day churn by 10 percentage points",
          "icon": "users"
        },
        "card_3": {
          "title": "Expansion Revenue",
          "description": "Launch 3 new upsell features",
          "icon": "trending-up"
        }
      }
    }
  ],
  "globalMotion": {
    "reducedMotionFallback": true,
    "defaultTransitionMs": 400
  }
}
```

**Validation Rules:**
- `deckMeta.title` is required, max 500 chars.
- `templateId` must exist in templates table (system or workspace-specific).
- `themeId` is optional; falls back to workspace default if omitted.
- `slides` array must have 1–`maxSlides` entries.
- Each slide `layoutId` must be a known layout (validate against template definitions).
- Slot names must match template slot definitions.
- SVG blocks are sanitized before persist.
- Text length is truncated with warning if it exceeds rules.

---

## Block Types & Content Schemas

### Block Type: `title`
```json
{
  "type": "title",
  "content": {
    "text": "Main Heading",
    "level": 1
  },
  "style": {
    "fontSize": "h1",
    "align": "left",
    "color": "primary"
  }
}
```

### Block Type: `text`
```json
{
  "type": "text",
  "content": {
    "text": "Body text or description...",
    "markdown": false
  },
  "style": {
    "fontSize": "body",
    "lineHeight": 1.5,
    "color": "neutral-900"
  }
}
```

### Block Type: `image`
```json
{
  "type": "image",
  "content": {
    "assetId": "ast_uuid",
    "alt": "Descriptive alt text",
    "caption": "Optional caption"
  },
  "style": {
    "objectFit": "cover",
    "border": "none"
  }
}
```

### Block Type: `svg`
```json
{
  "type": "svg",
  "content": {
    "svgCode": "<svg>...</svg>",
    "viewBox": "0 0 100 100",
    "preserveAspectRatio": "xMidYMid meet"
  },
  "style": {
    "fill": "currentColor",
    "stroke": "none"
  }
}
```

### Block Type: `card`
```json
{
  "type": "card",
  "content": {
    "title": "Card Title",
    "description": "Card description text",
    "icon": "icon_name",
    "imageAssetId": "ast_uuid"
  },
  "style": {
    "variant": "elevated",
    "align": "left",
    "iconSize": "lg"
  }
}
```

### Block Type: `columns`
```json
{
  "type": "columns",
  "content": {
    "columnCount": 2,
    "items": [
      { "title": "Column 1", "text": "..." },
      { "title": "Column 2", "text": "..." }
    ]
  },
  "style": {
    "gap": "md",
    "verticalAlign": "top"
  }
}
```

### Block Type: `cta`
```json
{
  "type": "cta",
  "content": {
    "text": "Get Started",
    "href": "https://example.com",
    "target": "_blank"
  },
  "style": {
    "variant": "primary",
    "size": "lg"
  }
}
```

---

## Animation Presets

Predefined, safe animation presets for blocks:

1. **fade-in** — Opacity 0 → 1 over 600ms.
2. **slide-in-left** — Translate from -100px left, opacity 0 → in-place, opacity 1 over 600ms.
3. **slide-in-right** — Same, from right.
4. **slide-in-top** — Same, from top.
5. **scale-up** — Scale 0.8 → 1, opacity 0 → 1 over 600ms.
6. **stagger** — Applied to a group; each child delays by 100ms relative to previous.

**Animation Configuration:**
```json
{
  "animation": {
    "preset": "fade-in",
    "delayMs": 100,
    "durationMs": 600,
    "trigger": "on-enter",
    "easing": "ease-in-out"
  }
}
```

All animations respect `prefers-reduced-motion` media query (fallback to instant transition).

---

## SVG Sanitization & Security

All SVG input (via API or workflow) must be sanitized before persistence:

**Forbidden Elements:** `<script>`, `<iframe>`, `<object>`, `<embed>`, `<link>`, `<style>` (unless in `<defs>`).
**Forbidden Attributes:** `onerror`, `onload`, `onclick`, `onmouseover`, any `on*` event handler.
**Forbidden Values:** `javascript:`, `data:text/html`, external URLs in `xlink:href` (except whitelisted CDNs).

**Sanitization Library:** Use `dompurify` with SVG config:
```javascript
DOMPurify.sanitize(svgCode, {
  ALLOWED_TAGS: ['svg', 'g', 'path', 'circle', 'rect', 'line', 'polyline', 'polygon', 'text', 'defs', 'use', 'clipPath', 'mask', 'image'],
  ALLOWED_ATTR: ['viewBox', 'preserveAspectRatio', 'd', 'cx', 'cy', 'r', 'x', 'y', 'width', 'height', 'fill', 'stroke', 'stroke-width', 'opacity', 'transform', 'class', 'id', 'href', 'xlink:href', 'clip-path', 'mask']
});
```

---

## MCP Server Transport & Auth

### Transport Modes
1. **stdio** (local, for Cursor/VSCode):
   - MCP server runs as child process.
   - Messages via stdin/stdout (JSON-RPC 2.0).
   - Use Node.js `mcp` package.

2. **HTTP/SSE** (hosted):
   - MCP server exposes `/sse` endpoint for long-polling or WebSocket upgrade.
   - Clients connect via token-based auth header.
   - Rate limits and timeout handling.

### Auth Strategy
1. **Personal Access Token (PAT)** for server-to-server (MVP):
   - Token issued via CLI or admin dashboard.
   - Passed in Authorization header: `Authorization: Bearer token_xxx`.
   - Scoped to workspace + read/write permissions.
   - Logged in audit logs.

2. **OAuth 2.0** (Phase 2+):
   - For end-user connected apps (Claude web, etc.).
   - Redirect flow with user consent.

### MCP Server Capabilities
```json
{
  "version": "1.0",
  "name": "presentation-cms-mcp",
  "description": "MCP server for Presentation CMS",
  "tools": [
    {
      "name": "createDeck",
      "description": "Create a new presentation deck",
      "inputSchema": { /* ... */ }
    },
    /* ... more tools ... */
  ],
  "resources": [],
  "prompts": [],
  "capabilities": {
    "experimental": {
      "mcp": "1.0"
    }
  }
}
```

---

## Frontend Architecture (Unified Workspace)

**Page:** `/app/decks/:deckId`

**State Management:** React Context + local state for draft edits.

**Layout:**
```
┌─────────────────────────────────────────────────────────┐
│ Header: [Deck Title] [Mode Tabs] [Publish] [Share] […]  │
├─────────────────────────────────────────────────────────┤
│ Sidebar              │  Canvas           │  Properties    │
│ ─────────────────────┼───────────────────┼────────────── │
│ [Slides List]       │  [Slide Preview]  │ [Block Editor] │
│ [+ Add Slide]       │                   │ [Theme Picker] │
│ [Theme Selector]    │                   │ [Animation CP] │
│ [Export]            │                   │ [Publish Flow] │
└─────────────────────┴───────────────────┴────────────────┘
```

**Mode Tabs:**
1. **Edit:** Default; allows drag/drop blocks, inline editing.
2. **Preview:** Read-only, full-slide preview; test animations.
3. **Present:** Full-screen, presenter controls (next/prev, timer, notes).

**Key Interactions:**
- **Add Block:** Click "+" → select type → drag to position → edit inline.
- **Edit Block:** Click block → panel opens on right.
- **Reorder Slides:** Drag slide in sidebar.
- **Apply Theme:** Dropdown in theme selector; live preview.
- **Publish:** "Publish" button → generate share link.
- **Start Presentation:** "Present" tab or keyboard shortcut (F5).

---

## Testing & Validation Strategy

### Unit Tests
- Domain models (Block, Slide, Deck).
- API endpoint contracts.
- SVG sanitization edge cases.
- Animation preset logic.
- Workflow JSON validation.

### Integration Tests
- API CRUD workflows (create deck → add slide → add block → publish).
- MCP tool validation and error handling.
- Workflow generation end-to-end.
- Permission and auth checks.

### E2E Tests
- User creates deck, edits, publishes, presents (happy path).
- AI generates deck via MCP tools and shares.
- Cross-client MCP compatibility (Cursor, Claude API, OpenAI).

### Acceptance Test Suite
- Generate 10-slide deck in < 30 seconds via MCP.
- Human edits generated deck in < 60 seconds.
- Deck presents without layout issues.
- SVG animation plays smoothly on desktop/mobile.
- Share link works for unauthenticated viewers.

---

## Error Handling & Edge Cases

### API Errors
- **400 Bad Request:** Invalid input schema. Return clear field-level errors.
- **401 Unauthorized:** Missing or invalid auth token.
- **403 Forbidden:** User lacks permission for workspace/resource.
- **404 Not Found:** Resource does not exist.
- **409 Conflict:** Idempotency key matches but different input.
- **422 Unprocessable Entity:** Validation failed (e.g., invalid layout ID, text overflow).
- **429 Too Many Requests:** Rate limit hit (per token, per tool).
- **500 Internal Server Error:** Log full error; return generic message.

### MCP Tool Errors
- All tools return `{ success: false, error: "..." }` on failure.
- Include error code and recoverable hints (e.g., "layout_not_found: apply a compatible template first").

### UI Edge Cases
- **Text Overflow:** Warn user; truncate with ellipsis and offer expansion.
- **Image Missing:** Show placeholder; allow re-upload.
- **SVG Invalid:** Show validation error; allow user to edit or remove.
- **No Slides:** Prompt to create first slide.
- **Unsupported Layout:** Fall back to default layout; warn user.

---

## Deployment & DevOps

### Local Development
- `docker-compose up` spins up PostgreSQL, S3-mock (MinIO), and app services.
- `.env.local` for secrets (DB URL, API keys).
- Hot reload via `npm run dev`.

### CI/CD
- GitHub Actions on every PR:
  - Lint + format checks.
  - Unit + integration tests.
  - API contract validation.
  - MCP tool schema validation.
- On merge to main:
  - Build Docker images.
  - Run E2E tests.
  - Deploy to staging.

### Production
- Docker containers on Render/Railway/self-hosted.
- PostgreSQL with automated backups (daily snapshots).
- S3 bucket with versioning enabled.
- CDN in front of static assets.
- Monitoring: Sentry for errors, Datadog for performance.
- Log aggregation: CloudWatch or Loki.

---

## Success Criteria (MVP Complete)

✓ User can create a deck with ≥10 slides using block-based editor.
✓ User can edit and present the same deck from one workspace page.
✓ User can apply theme, template, and publish deck.
✓ AI agent can generate a 10-slide deck from workflow JSON in < 30 seconds via MCP tools.
✓ Generated deck is viewable in presentation mode with no manual touch-up required.
✓ Deck supports SVG blocks with validated animation presets.
✓ MCP tools work from Cursor, Claude API, and OpenAI-hosted clients.
✓ All core API and MCP actions are logged and recoverable.
✓ SVG sanitization prevents XSS and script injection.
✓ Share link works for unauthenticated viewers in read-only mode.
✓ Responsive design works on desktop and tablet.
✓ Test coverage: ≥80% for core logic, ≥50% for UI.

---

## Constraints & Guardrails

1. **Scope:** No real-time collab, no advanced timeline animation editor, no BI tooling in Phase 1.
2. **Complexity:** Use presets only for motion; no custom keyframe authoring.
3. **Performance:** Deck render in < 2s. Slide transition in < 500ms. API response in < 1s.
4. **Security:** All SVG sanitized. All APIs auth-gated. All inputs validated. No external resource loads.
5. **Accessibility:** WCAG 2.1 AA. Support `prefers-reduced-motion`. All animations optional/stoppable.

---

## Next Actions for LLM Implementation

1. **Clarify missing details with the user:**
   - Exact layout types (5–10 layouts for MVP)?
   - Primary export target: web-only or web + PDF?
   - Single-tenant or multi-workspace auth from day one?
   - MCP transport: stdio only or stdio + HTTP?

2. **Create detailed folder structure** with TypeScript interfaces and Zod schemas.

3. **Implement Phase 0** (auth, DB schema, API scaffolding).

4. **Implement Phase 1** (CMS CRUD, editor UI, workspace shell).

5. **Iteratively build Phases 2–4**, running integration tests at each milestone.

6. **Validate against acceptance criteria** before declaring MVP complete.

---

## Implementation Guardrails

- **Always validate inputs** at API boundary (Zod).
- **Always sanitize SVG** before persistence and render.
- **Always check permissions** (user token + workspace ID) on every API call.
- **Always log actions** to audit table.
- **Always handle errors gracefully** (don't expose stack traces to client).
- **Always test edge cases** (empty deck, max text length, invalid layout, network failures).
- **Always use TypeScript** with strict mode enabled.
- **Always use prepared statements** (ORM handles this) to prevent SQL injection.

---

**End of System Prompt**

Remember: This is a living document. As you implement, refine ambiguities, document decisions, and update this prompt to reflect the actual design.
