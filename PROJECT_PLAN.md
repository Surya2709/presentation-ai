# Presentation CMS + AI Workflow Project Plan

## 1. Product Vision
Build a **presentation-focused CMS** where users compose slides using reusable building blocks (modules/cards/titles/descriptions/images/SVG), and where AI agents can generate/edit presentations by calling CMS APIs through MCP server tools.

Core outcome:
- Human users can create polished presentations visually.
- Human users can edit and present from a single web workspace.
- AI agents can produce/edit presentations from prompts using structured workflow JSON.
- Generated decks can include tasteful SVG-based motion for clearer storytelling.

---

## 2. Goals
1. Provide a block-based editor for building slide decks quickly.
2. Create a robust CMS API layer for presentation content and templates.
3. Expose CMS APIs as MCP tools so AI agents can automate deck creation.
4. Support a workflow JSON format with "slots" to map content into deck structures.
5. Deliver export/presentation-ready output (web viewer first, PPT/PDF next).
6. Support SVG-native blocks and animation presets that remain presentable and safe.
7. Make all CMS APIs available as MCP tools for cross-client AI integration.

## 3. Non-Goals (Phase 1)
- Full real-time collaborative editing.
- Advanced animation timeline editing.
- Complex BI/chart authoring (basic embeds only initially).

---

## 4. Primary Users
- **Content Creator**: builds and edits deck content manually.
- **Template Designer**: defines reusable themes/layouts/modules.
- **AI Agent / Automation**: creates and updates decks via MCP tools.
- **Presenter/Viewer**: consumes final presentation in a polished view.

---

## 5. MVP Scope

### 5.1 CMS Authoring
- Workspace and project/deck management.
- Slide editor with drag/drop block composition.
- Supported block types (initial):
  - `title`
  - `text` (description/body)
  - `image`
  - `svg` (inline or asset-backed)
  - `card` (icon/title/text)
  - `columns`
  - `cta` / highlight
- Theme controls: typography, colors, spacing presets.
- Animation presets (fade/slide/scale/sequence) with per-block duration and delay controls.
- Versioned save and draft/published states.

### 5.2 Presentation Runtime
- Full-screen deck viewer.
- Presenter mode basics (next/prev, progress, notes optional).
- Responsive rendering (desktop + tablet first).
- SVG animation playback with reduced-motion fallback.

### 5.3 AI + MCP Integration
- CMS APIs for CRUD operations on decks/slides/blocks.
- MCP server wrapper exposing tools such as:
  - `create_deck`
  - `add_slide`
  - `add_block`
  - `add_svg_block`
  - `update_block`
  - `set_block_animation`
  - `apply_template`
  - `publish_deck`
- Tool-safe schemas and validation.

### 5.4 Workflow JSON Slots
- Define structured JSON that describes deck intent and slot content.
- Map slots into templates/slide layouts.
- Deterministic generation mode (same input => same structure).
- Support optional `motion` metadata per slot (preset, delay, duration, trigger).

### 5.5 Unified Web Workspace (Edit + Present)
- Single deck workspace page (for example `/app/decks/:id`) with mode switch:
  - `Edit` mode for CMS operations.
  - `Present` mode for fullscreen presenting.
  - `Preview` mode for quick QA before publish.
- Shared state between modes (no page jump, instant switch).
- In-workspace actions:
  - edit slide content,
  - start presentation,
  - publish/update,
  - copy share link.
- Public read-only presentation page for viewers (for example `/p/:shareId`).

### 5.6 MCP-First API Exposure
- Every CMS domain API gets matching MCP tool coverage.
- Provide both MCP transports:
  - `stdio` for local agent tooling.
  - `streamable HTTP/SSE` for hosted integrations.
- Single tool catalog with stable naming and version tags.
- Works across Cursor, Claude, OpenAI, and other MCP-capable clients.

---

## 6. High-Level Architecture

1. **Frontend App**
   - Unified deck workspace UI (edit + present + preview).
   - SVG block editor + animation controls.
2. **Backend API**
   - Auth, deck services, slide/block services, template services.
3. **Data Layer**
   - Relational DB for entities + object storage for media.
4. **MCP Server**
   - Exposes API-backed tools for AI agents.
5. **MCP Adapter Layer**
   - Maps internal APIs to portable MCP tool contracts.
   - Handles client compatibility profiles and auth injection.
6. **Worker/Jobs**
   - Export generation (PDF/PPT), image/SVG optimization, async tasks.

Suggested stack (pragmatic default):
- Frontend: Next.js + TypeScript + component library.
- Backend: Node.js (NestJS/Express/Fastify) + TypeScript.
- DB: PostgreSQL.
- Storage: S3-compatible bucket.
- Queue: BullMQ / managed queue.

---

## 7. Data Model (Initial)

Key entities:
- `Workspace`
- `User`
- `Deck`
- `DeckVersion`
- `Slide`
- `Block`
- `Template`
- `Theme`
- `Asset`
- `AnimationPreset`
- `WorkflowRun` (AI generation run metadata)

Example `Block` shape:
```json
{
  "id": "blk_123",
  "type": "card",
  "slot": "value-prop-1",
  "position": { "x": 0, "y": 0, "w": 6, "h": 4 },
  "content": {
    "title": "Fast setup",
    "description": "Launch in days, not weeks",
    "imageAssetId": "ast_456"
  },
  "style": {
    "variant": "elevated",
    "align": "left"
  }
}
```

---

## 8. API Design (MVP)

### Deck APIs
- `POST /decks`
- `GET /decks/:id`
- `PATCH /decks/:id`
- `POST /decks/:id/publish`

### Slide APIs
- `POST /decks/:id/slides`
- `PATCH /slides/:id`
- `DELETE /slides/:id`

### Block APIs
- `POST /slides/:id/blocks`
- `PATCH /blocks/:id`
- `DELETE /blocks/:id`
- `POST /slides/:id/reorder-blocks`
- `PATCH /blocks/:id/animation`

### Template/Theme APIs
- `GET /templates`
- `POST /decks/:id/apply-template`

### Workflow APIs
- `POST /workflow-runs` (accepts workflow JSON + prompt context)
- `GET /workflow-runs/:id`

### Presentation APIs
- `POST /decks/:id/present/sessions` (start presenter session)
- `GET /decks/:id/present/state` (live presentation state)
- `PATCH /decks/:id/present/state` (advance slide, mode updates)

---

## 9. MCP Server Plan

### 9.1 MCP Tooling Strategy
Expose narrowly scoped, idempotent tools with JSON schemas:
- `createDeck(input)`
- `createSlide(input)`
- `upsertBlock(input)`
- `upsertSvgBlock(input)`
- `setBlockAnimation(input)`
- `setDeckTheme(input)`
- `generateDeckFromWorkflow(input)`

### 9.2 Safety + Reliability
- Input schema validation (zod/json schema).
- Permission checks by workspace/user token.
- Tool-level audit logs.
- Retry policies for transient failures.
- SVG sanitization (strip scripts/external refs/unsafe attributes).
- Per-tool rate limits and idempotency keys.

### 9.3 Interoperability Standards
- Canonical tool names and JSON schemas versioned as `v1`.
- MCP server capability metadata + health endpoints.
- Backward compatibility window for at least one previous tool version.
- Shared auth model:
  - personal access token for server-to-server use,
  - OAuth for end-user connected apps.

### 9.4 Agent Workflow
1. Agent receives user intent.
2. Agent builds/uses workflow JSON.
3. Agent calls MCP tools to create/update deck.
4. Backend persists version.
5. Agent returns share/view link.

---

## 10. Workflow JSON Slots Specification (Draft)

```json
{
  "deckMeta": {
    "title": "Q2 Product Strategy",
    "audience": "Leadership",
    "tone": "Executive, concise"
  },
  "templateId": "tpl_exec_01",
  "slides": [
    {
      "layout": "title-and-3-cards",
      "motion": { "preset": "stagger-cards", "trigger": "on-enter", "durationMs": 800 },
      "slots": {
        "title": "Top 3 Priorities",
        "card_1": { "title": "Activation", "description": "Improve onboarding conversion" },
        "card_2": { "title": "Retention", "description": "Reduce 30-day churn" },
        "card_3": { "title": "Expansion", "description": "Increase upsell pipeline" }
      }
    }
  ],
  "rules": {
    "maxSlides": 12,
    "imagePolicy": "licensed-only",
    "svgPolicy": "sanitized-only"
  }
}
```

Validation requirements:
- Required deck metadata fields.
- Supported layout IDs only.
- Slot type compatibility checks.
- Hard limits (slide/block count, text length).
- SVG whitelist and sanitizer pass required before publish/render.

---

## 11. UX Plan (Presentable Output)

- Clean, modern themes with strong typography.
- Consistent spacing/grid system for all layouts.
- Design token system (colors, radii, shadows, font scale).
- Presentation polish checks:
  - overflow detection,
  - text truncation warnings,
  - image quality checks,
  - motion quality checks (no jank, no over-animation).

Definition of “presentable” for MVP:
- Every generated deck passes layout constraints.
- No overlapping blocks.
- No clipped text in default viewport sizes.
- Theme consistency across slides.
- Motion remains subtle, readable, and optional for reduced-motion users.

---

## 12. Delivery Roadmap

## Phase 0: Foundation (Week 1)
- Repo setup, CI, lint/test baseline.
- DB schema + migration pipeline.
- Auth + workspace model.
- Define MCP tool naming/version convention (`v1` contracts).

## Phase 1: CMS Core (Weeks 2-4)
- Deck/slide/block CRUD APIs.
- Basic editor UI (block add/edit/reorder).
- Theme + template primitives.
- Unified deck workspace shell (edit/present/preview mode switch).

## Phase 2: Viewer + Publish (Weeks 5-6)
- Full-screen deck renderer.
- SVG render pipeline + animation preset runtime.
- Publish flow and shareable links.
- Draft vs published version handling.
- Presenter session APIs and live state controls.

## Phase 3: MCP + Agent Workflows (Weeks 7-8)
- MCP server with core tools.
- Workflow JSON ingestion + mapper.
- Workflow `motion` slot mapping and animation policy checks.
- Audit logging and tool validation.
- MCP transport support: `stdio` and streamable HTTP/SSE.
- Compatibility validation in Cursor, Claude, and OpenAI integrations.

## Phase 4: Quality + Export (Weeks 9-10)
- Visual polish constraints.
- PDF export (PPT export optional stretch).
- SVG sanitization hardening and animation performance tuning.
- E2E tests for human and agent flows.
- Cross-client MCP conformance test suite and docs.

---

## 13. Acceptance Criteria (MVP)
- User can create a deck with at least 10 slides using blocks.
- User can edit and present the same deck from one workspace page.
- User can apply a theme/template and publish deck.
- AI agent can generate a deck from workflow JSON via MCP tools.
- Generated deck is viewable in presentation mode.
- Deck supports SVG blocks with validated animation presets.
- MCP tools are usable from at least Cursor, Claude, and OpenAI-hosted clients.
- Core APIs and MCP actions are logged and recoverable.

---

## 14. Risks and Mitigations
- **Risk:** Layout quality from AI-generated content.
  - **Mitigation:** slot-level constraints + fallback truncation and warnings.
- **Risk:** Tool misuse by agents.
  - **Mitigation:** strict schema validation + permission boundaries.
- **Risk:** MCP client differences (transport/auth/schema quirks).
  - **Mitigation:** adapter layer, compatibility matrix tests, and versioned tool contracts.
- **Risk:** Untrusted SVG can introduce security issues.
  - **Mitigation:** sanitize on upload and render, enforce strict SVG allowlist, block external refs/scripts.
- **Risk:** Scope creep (animations/collab/export complexity).
  - **Mitigation:** keep MVP to preset-based animations only (no full timeline editor) until Phase 4 completion.

---

## 15. Implementation Checklist
- [ ] Finalize MVP scope and block taxonomy.
- [ ] Finalize DB schema and API contracts.
- [ ] Build CMS CRUD backend.
- [ ] Build editor UI with block system.
- [ ] Build viewer/publish flow.
- [ ] Build unified deck workspace (`edit` + `present` + `preview`) page.
- [ ] Implement SVG sanitization and animation preset engine.
- [ ] Implement MCP server wrapper.
- [ ] Implement MCP adapter layer for multi-client compatibility.
- [ ] Support MCP `stdio` and streamable HTTP/SSE transports.
- [ ] Implement workflow JSON slot mapper.
- [ ] Validate tool interoperability in Cursor, Claude, and OpenAI clients.
- [ ] Add validation, logs, and tests.
- [ ] Run pilot with 3 real presentation generation scenarios.

---

## 16. Immediate Next Decisions
1. Confirm primary tech stack (Next.js + Node + PostgreSQL?)
2. Confirm first 5 template/layout types.
3. Confirm MVP export target: web-only vs web + PDF.
4. Confirm auth mode: single-tenant first or multi-workspace from day one.
5. Confirm first MCP auth strategy: PAT only initially or PAT + OAuth in MVP.
6. Confirm deployment mode: self-hosted MCP server only or managed hosted MCP endpoint.
