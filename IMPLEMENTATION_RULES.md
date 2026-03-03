# Presentation CMS + AI Workflow: Implementation Rules & Constraints

This document specifies strict rules, guardrails, and decision guidelines for implementing the Presentation CMS system. Treat these as non-negotiable constraints unless explicitly overridden by architectural change approval.

---

## Table of Contents

1. [Code Quality & Standards](#code-quality--standards)
2. [Architecture & Design Rules](#architecture--design-rules)
3. [API & Data Contract Rules](#api--data-contract-rules)
4. [Security & Validation Rules](#security--validation-rules)
5. [Frontend Implementation Rules](#frontend-implementation-rules)
6. [MCP Tool Implementation Rules](#mcp-tool-implementation-rules)
7. [Testing & Validation Rules](#testing--validation-rules)
8. [Error Handling & Recovery Rules](#error-handling--recovery-rules)
9. [Performance & Optimization Rules](#performance--optimization-rules)
10. [Deployment & Operations Rules](#deployment--operations-rules)

---

## Code Quality & Standards

### Rule 1.1: TypeScript Configuration
- **Strict Mode Required:** All TypeScript projects must have `strict: true` in `tsconfig.json`.
- **No `any` Type:** Ban implicit `any`. Use explicit types or generics.
- **No `@ts-ignore`:** Every suppression must have a GitHub issue link as comment.
- **ESLint + Prettier:** Enforce via pre-commit hook. No merges without passing lint.

**Example:**
```typescript
// ✓ GOOD
interface CreateDeckInput {
  workspaceId: string;
  title: string;
  description?: string;
}

// ✗ BAD
function createDeck(input: any) { ... }
```

---

### Rule 1.2: Naming Conventions
- **API Routes:** Lowercase, kebab-case. `/api/v1/decks/:deckId/slides`.
- **Database Tables:** Lowercase, snake_case. `deck_versions`, `workspace_members`.
- **TypeScript Interfaces:** PascalCase. `CreateDeckInput`, `Block`, `AnimationPreset`.
- **Environment Variables:** UPPERCASE_SNAKE_CASE. `DATABASE_URL`, `S3_BUCKET_NAME`.
- **File Names:** Lowercase, kebab-case for non-component files; PascalCase for React components. `block-editor.ts`, `BlockEditor.tsx`.
- **Constants:** UPPERCASE_SNAKE_CASE. `MAX_DECK_TITLE_LENGTH = 500`.
- **MCP Tool Names:** camelCase, verb-noun. `createDeck`, `upsertBlock`, `setBlockAnimation`.

**Rationale:** Consistency reduces cognitive load and enables automated linting.

---

### Rule 1.3: Folder Structure (Monorepo)
```
presentation-cms/
├── apps/
│   ├── api/                    # Backend NestJS/Express app
│   │   ├── src/
│   │   │   ├── common/         # Shared utilities, middleware, guards
│   │   │   ├── auth/           # Auth service, JWT, permissions
│   │   │   ├── workspaces/     # Workspace domain
│   │   │   ├── decks/          # Deck domain
│   │   │   ├── slides/         # Slide domain
│   │   │   ├── blocks/         # Block domain
│   │   │   ├── templates/      # Template domain
│   │   │   ├── themes/         # Theme domain
│   │   │   ├── assets/         # Asset upload/storage
│   │   │   ├── workflows/      # Workflow execution engine
│   │   │   ├── presentations/  # Presentation/viewer sessions
│   │   │   ├── mcp-server/     # MCP tool wrappers and transport
│   │   │   ├── main.ts         # App entry point
│   │   │   └── app.module.ts   # Root module
│   │   ├── prisma/
│   │   │   ├── schema.prisma   # Database schema
│   │   │   └── migrations/     # Migration files
│   │   ├── test/               # Test fixtures, seeds
│   │   ├── Dockerfile
│   │   └── package.json
│   │
│   └── web/                    # Frontend Next.js app
│       ├── src/
│       │   ├── app/            # Next.js app router
│       │   │   ├── layout.tsx
│       │   │   ├── page.tsx
│       │   │   └── decks/
│       │   │       ├── [id]/
│       │   │       │   └── page.tsx
│       │   │       └── layout.tsx
│       │   ├── components/
│       │   │   ├── blocks/     # Block components
│       │   │   ├── editor/     # Editor UI
│       │   │   ├── viewer/     # Presentation viewer
│       │   │   ├── common/     # Shared components
│       │   │   └── ui/         # shadcn/ui imports
│       │   ├── hooks/          # Custom React hooks
│       │   ├── lib/            # Utilities, API client, validation
│       │   ├── types/          # TypeScript interfaces
│       │   ├── context/        # React Context providers
│       │   └── styles/         # Global styles
│       ├── public/
│       ├── Dockerfile
│       └── package.json
│
├── packages/                   # Shared libraries
│   ├── types/                  # Shared TypeScript types and interfaces
│   │   └── src/
│   │       ├── api.ts          # API request/response types
│   │       ├── domain.ts       # Domain entities (Block, Slide, Deck, etc.)
│   │       ├── mcp.ts          # MCP tool input/output schemas
│   │       ├── workflow.ts     # Workflow JSON schema
│   │       └── index.ts
│   │
│   └── validation/             # Zod schemas for all inputs
│       └── src/
│           ├── deck.ts         # Deck schema validators
│           ├── block.ts        # Block schema validators
│           ├── workflow.ts     # Workflow JSON validators
│           ├── svg.ts          # SVG validation rules
│           └── index.ts
│
├── docker-compose.yml          # Local dev environment
├── .github/workflows/          # CI/CD actions
├── README.md
├── ARCHITECTURE.md             # Detailed architecture decisions
└── package.json (root)
```

---

### Rule 1.4: Commit Message Format
All commits must follow Conventional Commits:
```
<type>(<scope>): <subject>

<body>

<footer>
```

**Types:** `feat`, `fix`, `refactor`, `docs`, `test`, `chore`, `ci`.
**Scope:** `api`, `web`, `mcp`, `db`, `auth`, etc.
**Subject:** Lowercase, imperative, no period. Max 50 chars.
**Body:** Explain *why*, not *what*. Max 72 chars per line.

**Example:**
```
feat(blocks): add SVG block type with sanitization

Implement new SVG block type that accepts raw SVG code.
Sanitize input using DOMPurify to prevent XSS.
Add animation preset support for SVG blocks.

Closes #42
```

---

## Architecture & Design Rules

### Rule 2.1: Domain-Driven Design (DDD)
- **Entities:** Define bounded domains (Workspace, Deck, Slide, Block, Template, Theme, Workflow).
- **Value Objects:** Immutable, e.g., `Position`, `AnimationPreset`, `ThemeColors`.
- **Repositories:** Abstract data access. One repository per aggregate (e.g., `DeckRepository`).
- **Services:** Business logic lives here, not in routes/controllers.
- **No Cross-Domain Logic:** Never call one domain service from another. Use events or separate orchestration layer.

**Example Structure:**
```typescript
// src/decks/deck.entity.ts
export class Deck {
  id: string;
  title: string;
  status: 'draft' | 'published';
  slides: Slide[];

  constructor(data) { ... }
  
  addSlide(slide: Slide): void { ... }
  publish(): void { ... }
  applyTheme(themeId: string): void { ... }
}

// src/decks/deck.repository.ts
export interface DeckRepository {
  save(deck: Deck): Promise<void>;
  findById(id: string): Promise<Deck | null>;
  findByWorkspaceId(workspaceId: string): Promise<Deck[]>;
}

// src/decks/deck.service.ts
@Injectable()
export class DeckService {
  constructor(
    private deckRepository: DeckRepository,
    private themeService: ThemeService,  // Inject service, not repository
    private auditLog: AuditLogService
  ) {}

  async createDeck(input: CreateDeckInput): Promise<Deck> {
    const deck = new Deck(input);
    await this.deckRepository.save(deck);
    await this.auditLog.log('deck_created', deck.id);
    return deck;
  }
}

// src/decks/deck.controller.ts
@Controller('decks')
export class DeckController {
  constructor(private deckService: DeckService) {}

  @Post()
  async create(@Body() input: CreateDeckInput) {
    const deck = await this.deckService.createDeck(input);
    return { data: deck };
  }
}
```

**Rationale:** Isolates business logic from HTTP concerns. Enables testing without mocking HTTP.

---

### Rule 2.2: Single Responsibility Per Layer
- **API Layer:** Only HTTP concerns (parsing, validation, serialization).
- **Service Layer:** Business logic (validation, orchestration, permissions).
- **Repository Layer:** Data persistence only.
- **Domain Layer:** Entity behavior and invariants.

**Do Not:**
- Call repositories from controllers. Always go through services.
- Put business logic in repositories or entities.
- Do HTTP I/O in service classes.

---

### Rule 2.3: Immutability & Copy-on-Write
- **Blocks, Slides, Decks:** Treat as immutable after creation.
- **Updates:** Return new entity with changes; don't mutate in-place.
- **State Management (Frontend):** Use React Context with immer or zustand to handle immutable updates cleanly.

**Example:**
```typescript
// ✓ GOOD
const updatedBlock = { ...block, content: { ...block.content, title: 'New Title' } };

// ✗ BAD
block.content.title = 'New Title';  // Mutates original
```

---

### Rule 2.4: No Circular Dependencies
- Use dependency injection to break cycles.
- If two modules depend on each other, create a third module that imports both.
- Use NestJS's `forwardRef()` only as last resort (document with GitHub issue).

**Example:**
```typescript
// ✗ BAD: Deck imports Theme, Theme imports Deck
// src/decks/deck.service.ts
import { ThemeService } from '../themes/theme.service';

// src/themes/theme.service.ts
import { DeckService } from '../decks/deck.service';

// ✓ GOOD: Create a Style Orchestrator
// src/common/style-orchestrator.service.ts
export class StyleOrchestratorService {
  constructor(
    private deckService: DeckService,
    private themeService: ThemeService
  ) {}

  async applyThemeToDecks(themeId: string): Promise<void> {
    // Orchestrate between decks and themes
  }
}
```

---

## API & Data Contract Rules

### Rule 3.1: Versioned API Endpoints
- **Current Version:** `/api/v1/...` for all endpoints.
- **Future Versions:** Only create `/api/v2/...` if breaking change is unavoidable.
- **Backward Compatibility:** Support at least one previous version for 6+ months.
- **Deprecation Path:** Communicate via headers and docs before removal.

**Example:**
```typescript
@Controller('api/v1/decks')
export class DeckControllerV1 { ... }

// In future, if needed:
@Controller('api/v2/decks')
export class DeckControllerV2 { ... }
```

---

### Rule 3.2: Request/Response Envelope
All API responses must follow a consistent envelope:

```json
{
  "success": boolean,
  "data": any | null,
  "error": {
    "code": string,
    "message": string,
    "details": object
  } | null,
  "meta": {
    "timestamp": ISO8601,
    "requestId": string
  }
}
```

**Example Success:**
```json
{
  "success": true,
  "data": { "deckId": "deck_123", "title": "Q2 Strategy" },
  "error": null,
  "meta": { "timestamp": "2025-01-15T10:30:00Z", "requestId": "req_abc123" }
}
```

**Example Error:**
```json
{
  "success": false,
  "data": null,
  "error": {
    "code": "LAYOUT_NOT_FOUND",
    "message": "Layout 'title-and-5-cards' is not supported in this template.",
    "details": { "layoutId": "title-and-5-cards", "supportedLayouts": ["title-only", "title-and-3-cards"] }
  },
  "meta": { "timestamp": "2025-01-15T10:30:00Z", "requestId": "req_abc123" }
}
```

**Rationale:** Consistent envelope enables predictable client-side error handling.

---

### Rule 3.3: Input Validation at Boundary
- **All inputs** must be validated using Zod at API boundary before passing to service layer.
- **Zod Schemas** live in `packages/validation/src/`.
- **Error Response:** Return `400 Bad Request` with field-level errors.

**Example:**
```typescript
// packages/validation/src/deck.ts
export const CreateDeckInputSchema = z.object({
  workspaceId: z.string().uuid(),
  title: z.string().min(1).max(500),
  description: z.string().max(1000).optional(),
  templateId: z.string().uuid().optional(),
  themeId: z.string().uuid().optional(),
});

// apps/api/src/decks/deck.controller.ts
import { CreateDeckInputSchema } from '@packages/validation';

@Post()
async create(@Body() input: unknown) {
  const parsed = CreateDeckInputSchema.safeParse(input);
  if (!parsed.success) {
    return {
      success: false,
      error: {
        code: 'VALIDATION_ERROR',
        details: parsed.error.flatten(),
      }
    };
  }
  return { success: true, data: await this.deckService.createDeck(parsed.data) };
}
```

---

### Rule 3.4: Pagination Standards
- **Limit:** Default 20, max 100 items per page.
- **Offset-Based:** Use `limit` and `offset` query params.
- **Response Format:**
```json
{
  "success": true,
  "data": {
    "items": [...],
    "pagination": {
      "total": 150,
      "limit": 20,
      "offset": 0,
      "hasMore": true
    }
  }
}
```

---

### Rule 3.5: Idempotency
- **PUT/POST to create/update:** Accept `idempotencyKey` header (UUID).
- **On retry:** Return same result if key already processed (within 24 hours).
- **MCP Tools:** All tools must support `idempotencyKey` in input schema.

**Example:**
```typescript
@Post('decks')
async create(
  @Body() input: CreateDeckInput,
  @Headers('idempotency-key') idempotencyKey?: string
) {
  // Check if idempotencyKey was already processed
  const existing = await this.idempotencyStore.get(idempotencyKey);
  if (existing) return existing;

  const result = await this.deckService.createDeck(input);
  await this.idempotencyStore.set(idempotencyKey, result);
  return result;
}
```

---

## Security & Validation Rules

### Rule 4.1: Authentication & Authorization
- **Auth Middleware:** Every endpoint must have auth middleware (except public share viewer).
- **Permission Check:** Service layer checks: `user_can_access_workspace(userId, workspaceId)`.
- **Audit Log:** Every mutating action logged with user ID and timestamp.

**Example:**
```typescript
@UseGuards(AuthGuard)
@Controller('decks')
export class DeckController {
  @Post()
  @UseGuards(PermissionGuard('workspace:editor'))
  async create(@User() user: User, @Body() input: CreateDeckInput) {
    // PermissionGuard ensures user.role in workspace is 'editor' or higher
    return this.deckService.createDeck(user.workspaceId, input);
  }
}

// src/common/guards/permission.guard.ts
export function PermissionGuard(requiredRole: string) {
  return Injectable() class {
    canActivate(context: ExecutionContext) {
      const request = context.switchToHttp().getRequest();
      const user = request.user;
      const workspaceId = request.body.workspaceId || request.params.workspaceId;
      
      if (!user.workspaceIds[workspaceId]) return false;
      if (this.roleHierarchy[user.role[workspaceId]] < this.roleHierarchy[requiredRole]) {
        return false;
      }
      return true;
    }
  };
}
```

---

### Rule 4.2: SVG Sanitization (CRITICAL)
- **All SVG inputs** (API upload, workflow JSON, block content) must be sanitized before persistence.
- **Library:** Use `dompurify` with strict SVG config (see System Prompt, section "SVG Sanitization & Security").
- **Test Coverage:** Every SVG sanitization function must have unit tests covering:
  - Script injection attempts (`<script>`, `onerror`, `onclick`).
  - External resource loading (`xlink:href` to external URLs).
  - Event handlers (all `on*` attributes).
  - Dangerous elements (`<iframe>`, `<embed>`, `<object>`).

**Example Test:**
```typescript
describe('SVG Sanitization', () => {
  it('should remove script tags', () => {
    const input = '<svg><script>alert("xss")</script></svg>';
    const output = sanitizeSvg(input);
    expect(output).not.toContain('<script>');
  });

  it('should remove onerror handlers', () => {
    const input = '<svg><circle onerror="alert(1)" r="50"></svg>';
    const output = sanitizeSvg(input);
    expect(output).not.toContain('onerror');
  });

  it('should remove external xlink:href', () => {
    const input = '<svg><image xlink:href="https://evil.com/image.jpg"></image></svg>';
    const output = sanitizeSvg(input);
    expect(output).not.toContain('https://evil.com');
  });
});
```

---

### Rule 4.3: Input Size Limits
- **Text Block:** Max 500 chars (soft), truncate with warning at 550 chars.
- **SVG Code:** Max 100KB.
- **Image Upload:** Max 10MB, max 5000x5000 pixels.
- **Deck Slides:** Max 100 slides per deck.
- **Blocks per Slide:** Max 20 blocks.
- **Request Body:** Max 5MB.

**Implementation:**
```typescript
// Middleware
app.use(express.json({ limit: '5mb' }));

// Per-field validation in Zod
export const CreateBlockInputSchema = z.object({
  slideId: z.string().uuid(),
  type: z.enum(['title', 'text', 'image', 'svg', 'card', 'columns', 'cta']),
  content: z.object({
    text: z.string().max(500).optional(),
    svgCode: z.string().max(102400).optional(),  // 100KB in bytes
  }),
});
```

---

### Rule 4.4: Rate Limiting
- **API Endpoints:** 100 requests per minute per user token.
- **MCP Tools:** 50 tool calls per minute per PAT.
- **Public Share Endpoint:** 1000 requests per minute (per IP, sliding window).
- **Auth Endpoints:** 10 failed attempts per 15 minutes (lock account temporarily).

**Implementation:**
```typescript
import { ThrottlerModule } from '@nestjs/throttler';

@Module({
  imports: [
    ThrottlerModule.forRoot([
      {
        ttl: 60000,        // 1 minute
        limit: 100,        // 100 requests
        skipSuccessfulRequests: false,
      },
    ]),
  ],
})
export class AppModule {}

@UseGuards(ThrottlerGuard)
@Controller('api/v1')
export class ApiController { ... }
```

---

### Rule 4.5: Secrets Management
- **No secrets in code.** All secrets in environment variables.
- **Local dev:** `.env.local` (gitignored).
- **Secrets Vault:** Use AWS Secrets Manager, HashiCorp Vault, or similar in production.
- **Rotation:** Rotate API keys, database passwords, JWT secrets every 90 days.
- **Log Scrubbing:** Never log passwords, tokens, or API keys (scrub in logs middleware).

**Example:**
```typescript
// ✓ GOOD
const dbUrl = process.env.DATABASE_URL;
const jwtSecret = process.env.JWT_SECRET;

// ✗ BAD
const jwtSecret = 'super-secret-key-hardcoded';
```

---

## Frontend Implementation Rules

### Rule 5.1: Component Organization
- **Presentational Components:** No API calls, no Redux/Context consumption. Pure props-based.
- **Container Components:** Handle data fetching, state, and pass down to presentational components.
- **Single Responsibility:** One component = one visual feature.

**Example:**
```typescript
// ✓ GOOD: Presentational
export function BlockCard({ block, onEdit, onDelete }: BlockCardProps) {
  return (
    <div className="block">
      <h3>{block.type}</h3>
      <button onClick={onEdit}>Edit</button>
      <button onClick={onDelete}>Delete</button>
    </div>
  );
}

// ✓ GOOD: Container
export function BlockCardContainer({ blockId }: { blockId: string }) {
  const block = useBlock(blockId);
  const handleEdit = () => { /* ... */ };
  const handleDelete = () => { /* ... */ };
  return <BlockCard block={block} onEdit={handleEdit} onDelete={handleDelete} />;
}

// ✗ BAD: Mixed concerns
export function BlockCard({ blockId }: { blockId: string }) {
  const [block, setBlock] = useState(null);
  useEffect(() => {
    fetch(`/api/blocks/${blockId}`).then(r => r.json()).then(setBlock);
  }, [blockId]);
  return <div>{block?.type}</div>;
}
```

---

### Rule 5.2: React Hooks Rules
- **Only call hooks at top level** (not in loops, conditions, or nested functions).
- **Custom Hooks:** Name starts with `use`. Example: `useBlock()`, `useDeckEditor()`.
- **Hook Dependencies:** Always specify all dependencies in `useEffect` / `useMemo` / `useCallback` dependency arrays.
- **No Infinite Loops:** Lint with `exhaustive-deps` ESLint rule enabled.

---

### Rule 5.3: State Management (Context)
- **Colocate state:** Keep state as close to where it's used as possible.
- **Context for shared state:** Use React Context for workspace-level state (current deck, user, theme).
- **Local state for UI:** Use `useState` for form inputs, dropdowns, animations.
- **Avoid prop drilling:** If passing >3 props through multiple levels, lift to Context.

**Example:**
```typescript
// src/context/deck-context.tsx
export const DeckContext = createContext<DeckContextValue | null>(null);

export function DeckProvider({ children, deckId }: { children: React.ReactNode; deckId: string }) {
  const [deck, setDeck] = useState<Deck | null>(null);
  const [slides, setSlides] = useState<Slide[]>([]);
  const [mode, setMode] = useState<'edit' | 'present' | 'preview'>('edit');

  useEffect(() => {
    fetch(`/api/decks/${deckId}`).then(r => r.json()).then(d => {
      setDeck(d.data);
      setSlides(d.data.slides);
    });
  }, [deckId]);

  return (
    <DeckContext.Provider value={{ deck, slides, mode, setMode, setDeck, setSlides }}>
      {children}
    </DeckContext.Provider>
  );
}

export function useDeck() {
  const context = useContext(DeckContext);
  if (!context) throw new Error('useDeck must be used within DeckProvider');
  return context;
}

// Usage in component
export function BlockEditor() {
  const { slides, setSlides } = useDeck();
  // ...
}
```

---

### Rule 5.4: Form Handling with React Hook Form
- **Use `react-hook-form`** for all forms (block editor, deck settings, etc.).
- **Validation:** Use Zod schemas (same as backend).
- **Uncontrolled components:** Prefer uncontrolled components with hook form.

**Example:**
```typescript
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { CreateBlockInputSchema } from '@packages/validation';

export function BlockEditorForm() {
  const { register, handleSubmit, watch, formState: { errors } } = useForm({
    resolver: zodResolver(CreateBlockInputSchema),
  });

  const onSubmit = async (data) => {
    const response = await fetch('/api/blocks', { method: 'POST', body: JSON.stringify(data) });
    // ...
  };

  return (
    <form onSubmit={handleSubmit(onSubmit)}>
      <input {...register('content.text')} placeholder="Block text" />
      {errors.content?.text && <span>{errors.content.text.message}</span>}
      <button type="submit">Save Block</button>
    </form>
  );
}
```

---

### Rule 5.5: Styling Standards
- **TailwindCSS only:** No inline styles or CSS modules (except global styles).
- **Design Tokens:** Use CSS variables defined in `tailwind.config.ts` for colors, spacing, fonts.
- **No magic numbers:** All spacing/sizing should use Tailwind scale (4px, 8px, 12px, 16px, etc.).
- **Dark mode:** Support `dark:` prefix for dark theme variants.
- **Responsive:** Mobile-first; use `sm:`, `md:`, `lg:`, `xl:` breakpoints.

**Example:**
```tsx
// ✓ GOOD
<div className="bg-primary-500 dark:bg-primary-900 p-4 md:p-6 rounded-lg shadow-md">
  <h1 className="text-2xl md:text-3xl font-semibold text-neutral-900 dark:text-neutral-50">Title</h1>
  <p className="text-sm md:text-base text-neutral-700 dark:text-neutral-300 mt-2">Description</p>
</div>

// ✗ BAD
<div style={{ backgroundColor: '#3B82F6', padding: '15px', borderRadius: '8px' }}>
  <h1 style={{ fontSize: '24px', fontWeight: '600' }}>Title</h1>
</div>
```

---

### Rule 5.6: Image Optimization
- **Use Next.js `<Image>` component** for all images (not `<img>`).
- **Set explicit width/height** to prevent layout shift.
- **Lazy load:** Default behavior; override only if critical above fold.

**Example:**
```tsx
import Image from 'next/image';

export function BlockPreview({ imageAssetId, alt }: BlockPreviewProps) {
  return (
    <Image
      src={`/api/assets/${imageAssetId}`}
      alt={alt}
      width={400}
      height={300}
      className="rounded-lg object-cover"
      priority={false}
    />
  );
}
```

---

## MCP Tool Implementation Rules

### Rule 6.1: Tool Input/Output Schemas
- **Input Schema:** Defined in Zod + converted to JSON Schema for MCP catalog.
- **Output Schema:** Consistent `{ success, data, error, meta }` envelope (see Rule 3.2).
- **All schemas versioned:** `v1` in tool name; backward-compat path documented.

**Example:**
```typescript
// src/mcp-server/tools/create-deck.tool.ts
import { z } from 'zod';

export const CreateDeckInputSchema = z.object({
  workspaceId: z.string().uuid(),
  title: z.string().min(1).max(500),
  description: z.string().max(1000).optional(),
  templateId: z.string().uuid().optional(),
  themeId: z.string().uuid().optional(),
  idempotencyKey: z.string().uuid().optional(),
});

export type CreateDeckInput = z.infer<typeof CreateDeckInputSchema>;

export async function createDeck(input: CreateDeckInput): Promise<CreateDeckOutput> {
  try {
    const validated = CreateDeckInputSchema.parse(input);
    const deck = await deckService.createDeck(validated);
    return { success: true, data: deck, error: null };
  } catch (err) {
    return { success: false, data: null, error: { code: 'CREATION_FAILED', message: err.message } };
  }
}

// Convert to MCP tool definition
export const CREATE_DECK_TOOL = {
  name: 'createDeck',
  description: 'Create a new presentation deck.',
  inputSchema: zodToJsonSchema(CreateDeckInputSchema),
};
```

---

### Rule 6.2: Tool Idempotency & Replay Safety
- **Idempotency Key:** Every tool input must accept an optional `idempotencyKey` (UUID).
- **Replay Safety:** Same idempotency key with same input = same output (always).
- **Storage:** Idempotency results cached for 24 hours.

**Example:**
```typescript
// src/common/idempotency.service.ts
@Injectable()
export class IdempotencyService {
  async executeOnce<T>(
    idempotencyKey: string,
    executor: () => Promise<T>
  ): Promise<T> {
    const cached = await this.cache.get(`idempotency:${idempotencyKey}`);
    if (cached) return JSON.parse(cached);

    const result = await executor();
    await this.cache.set(`idempotency:${idempotencyKey}`, JSON.stringify(result), 24 * 60 * 60);
    return result;
  }
}

// Usage in MCP tool
export async function createDeck(input: CreateDeckInput) {
  if (!input.idempotencyKey) input.idempotencyKey = generateUUID();

  return idempotencyService.executeOnce(input.idempotencyKey, () => {
    return deckService.createDeck(input);
  });
}
```

---

### Rule 6.3: MCP Tool Permissions
- **Workspace Scoping:** Tool input must include `workspaceId`; validate token has access.
- **Permission Levels:** Check token has `read` or `write` scope for operation.
- **Audit Log:** Every tool call logged with user/token ID, inputs, outputs, duration.

**Example:**
```typescript
@Injectable()
export class McpAuthGuard {
  async validateToken(token: string, requiredScope: 'read' | 'write'): Promise<TokenPayload> {
    const payload = await this.tokenService.verify(token);
    if (!payload) throw new UnauthorizedException('Invalid token');
    if (payload.scope !== requiredScope && payload.scope !== 'admin') {
      throw new ForbiddenException('Token does not have required scope');
    }
    return payload;
  }
}

// Usage
export async function createDeck(input: CreateDeckInput, token: string) {
  const auth = await mcpAuthGuard.validateToken(token, 'write');
  if (!auth.workspaceIds.includes(input.workspaceId)) {
    throw new ForbiddenException('Token does not have access to workspace');
  }

  const result = await deckService.createDeck(input);
  await auditLog.log('mcp_tool_called', { tool: 'createDeck', workspaceId: input.workspaceId, status: 'success' });
  return { success: true, data: result };
}
```

---

### Rule 6.4: Error Messages in MCP Tools
- **User-Friendly:** Errors should guide users on next steps.
- **Actionable:** Include suggestions for recovery.
- **No Stack Traces:** Never expose internal error details to client.

**Example:**
```json
{
  "success": false,
  "error": {
    "code": "INVALID_LAYOUT",
    "message": "Layout 'title-and-5-cards' is not supported. Supported layouts: title-only, title-and-3-cards, 2-column.",
    "details": {
      "requestedLayout": "title-and-5-cards",
      "supportedLayouts": ["title-only", "title-and-3-cards", "2-column"],
      "suggestion": "Apply a compatible template first, then retry."
    }
  }
}
```

---

### Rule 6.5: MCP Tool Testing
- **Unit Tests:** Mock backend services, test input validation.
- **Integration Tests:** Call tool against real DB (in-memory/test fixture), verify state change.
- **E2E Tests:** Call tool from actual MCP client, verify end-to-end flow.

**Example:**
```typescript
describe('createDeck MCP Tool', () => {
  let deckService: DeckService;
  let idempotencyService: IdempotencyService;

  beforeEach(() => {
    deckService = new DeckService();
    idempotencyService = new IdempotencyService();
  });

  it('should create a deck with valid input', async () => {
    const result = await createDeck({
      workspaceId: 'ws_123',
      title: 'Test Deck',
    }, 'valid_token');

    expect(result.success).toBe(true);
    expect(result.data?.deckId).toBeDefined();
  });

  it('should be idempotent with same idempotencyKey', async () => {
    const key = generateUUID();
    const result1 = await createDeck({ workspaceId: 'ws_123', title: 'Test', idempotencyKey: key }, 'token');
    const result2 = await createDeck({ workspaceId: 'ws_123', title: 'Test', idempotencyKey: key }, 'token');

    expect(result1.data?.deckId).toBe(result2.data?.deckId);
  });

  it('should reject invalid workspace ID', async () => {
    const result = await createDeck({ workspaceId: 'invalid', title: 'Test' }, 'token');
    expect(result.success).toBe(false);
    expect(result.error?.code).toBe('INVALID_WORKSPACE_ID');
  });
});
```

---

## Testing & Validation Rules

### Rule 7.1: Test Coverage Requirements
- **Core business logic (services):** ≥90% coverage.
- **API endpoints:** ≥80% coverage.
- **UI components:** ≥70% coverage.
- **MCP tools:** ≥85% coverage.
- **Overall project:** ≥75% coverage target.

**Measurement:**
```bash
# Run with coverage report
npm run test:coverage

# Fail CI if below threshold
npm run test:coverage -- --coverage-threshold=75
```

---

### Rule 7.2: Test File Structure
```
src/
└── decks/
    ├── deck.entity.ts
    ├── deck.entity.spec.ts          # Unit tests for entity
    ├── deck.service.ts
    ├── deck.service.spec.ts         # Unit tests for service
    ├── deck.controller.ts
    ├── deck.controller.spec.ts      # Unit tests for controller
    └── deck.e2e.spec.ts             # E2E tests for deck flow
```

---

### Rule 7.3: Test Naming Convention
```typescript
describe('DeckService', () => {
  describe('createDeck', () => {
    it('should create a deck with valid input', async () => { ... });
    it('should throw if title exceeds max length', async () => { ... });
    it('should throw if workspace does not exist', async () => { ... });
    it('should apply theme if themeId provided', async () => { ... });
  });

  describe('publishDeck', () => {
    it('should change status from draft to published', async () => { ... });
    it('should throw if deck does not exist', async () => { ... });
  });
});
```

---

### Rule 7.4: Mock & Fixture Strategy
- **Database:** Use test database (separate PostgreSQL instance or in-memory).
- **S3:** Mock with MinIO locally, actual AWS S3 in CI.
- **Services:** Mock dependencies in unit tests; use real dependencies in integration tests.
- **Fixtures:** Pre-seed test data in `test/fixtures/` (users, workspaces, decks).

**Example:**
```typescript
// test/fixtures/seed.ts
export async function seedTestData() {
  const user = await userRepository.save(new User({ email: 'test@example.com' }));
  const workspace = await workspaceRepository.save(new Workspace({ ownerId: user.id, name: 'Test Workspace' }));
  const deck = await deckRepository.save(new Deck({ workspaceId: workspace.id, title: 'Test Deck' }));
  return { user, workspace, deck };
}

// test/deck.service.spec.ts
describe('DeckService', () => {
  let fixtures: ReturnType<typeof seedTestData>;

  beforeAll(async () => {
    fixtures = await seedTestData();
  });

  it('should update deck title', async () => {
    const updated = await deckService.updateDeck(fixtures.deck.id, { title: 'New Title' });
    expect(updated.title).toBe('New Title');
  });
});
```

---

### Rule 7.5: E2E Test Scenarios
Every major user flow must have an E2E test:

1. **Human Creates Deck:** Login → create deck → add slides → add blocks → publish → share.
2. **AI Generates Deck:** Workflow JSON → MCP tool call → deck created → viewable.
3. **Present Flow:** Open deck → start presentation → navigate slides → exit.
4. **Edit & Re-Publish:** Publish deck → edit → publish again → verify version history.

---

## Error Handling & Recovery Rules

### Rule 8.1: Error Codes (Enum)
All API and MCP errors must use one of these codes:

```typescript
export enum ErrorCode {
  // 4xx Client Errors
  VALIDATION_ERROR = 'VALIDATION_ERROR',
  INVALID_INPUT = 'INVALID_INPUT',
  UNAUTHORIZED = 'UNAUTHORIZED',
  FORBIDDEN = 'FORBIDDEN',
  NOT_FOUND = 'NOT_FOUND',
  CONFLICT = 'CONFLICT',
  RATE_LIMITED = 'RATE_LIMITED',

  // 5xx Server Errors
  INTERNAL_SERVER_ERROR = 'INTERNAL_SERVER_ERROR',
  SERVICE_UNAVAILABLE = 'SERVICE_UNAVAILABLE',
  DATABASE_ERROR = 'DATABASE_ERROR',
  EXTERNAL_SERVICE_ERROR = 'EXTERNAL_SERVICE_ERROR',

  // Domain-Specific
  INVALID_LAYOUT = 'INVALID_LAYOUT',
  INVALID_TEMPLATE = 'INVALID_TEMPLATE',
  SVG_SANITIZATION_FAILED = 'SVG_SANITIZATION_FAILED',
  INVALID_ANIMATION_PRESET = 'INVALID_ANIMATION_PRESET',
  WORKSPACE_NOT_FOUND = 'WORKSPACE_NOT_FOUND',
  DECK_NOT_FOUND = 'DECK_NOT_FOUND',
  SLIDE_NOT_FOUND = 'SLIDE_NOT_FOUND',
  BLOCK_NOT_FOUND = 'BLOCK_NOT_FOUND',
}
```

---

### Rule 8.2: Error Handling in API Controllers
- **Catch all errors** at controller level.
- **Log errors** with full context (user ID, workspace ID, request ID).
- **Return appropriate HTTP status** and ErrorCode.
- **Never return stack traces** to client (log internally only).

**Example:**
```typescript
@Post('decks')
async create(@Body() input: CreateDeckInput, @Req() req: Request) {
  try {
    return { success: true, data: await this.deckService.createDeck(input) };
  } catch (err) {
    this.logger.error('Deck creation failed', {
      error: err.message,
      stack: err.stack,
      userId: req.user?.id,
      workspaceId: input.workspaceId,
      requestId: req.id,
    });

    if (err instanceof ValidationError) {
      return { success: false, error: { code: ErrorCode.VALIDATION_ERROR, message: err.message } };
    }
    if (err instanceof NotFoundError) {
      return { success: false, error: { code: ErrorCode.NOT_FOUND, message: err.message } };
    }
    
    return { success: false, error: { code: ErrorCode.INTERNAL_SERVER_ERROR, message: 'An error occurred. Please try again.' } };
  }
}
```

---

### Rule 8.3: Graceful Degradation
- **Non-Critical Failures:** Log warning, return partial data, inform client.
- **Critical Failures:** Return error response, do not partially persist.

**Example:**
```typescript
// ✓ GOOD: SVG sanitization fails, return without animation
async function createBlockWithOptionalAnimation(input) {
  const block = await blockRepository.save(input);
  
  try {
    if (input.svgCode) {
      block.content.svgCode = sanitizeSvg(input.svgCode);
    }
  } catch (err) {
    this.logger.warn('SVG sanitization failed, creating block without SVG', { error: err.message });
    // Return block anyway, without SVG
  }

  return block;
}

// ✗ BAD: Fail entire operation if secondary task fails
async function createBlockWithAnimation(input) {
  const block = await blockRepository.save(input);
  const animationPreset = await animationService.getPreset(input.animationPreset); // Throws
  return block;
}
```

---

## Performance & Optimization Rules

### Rule 9.1: Database Query Optimization
- **No N+1 Queries:** Always eager-load related entities with joins or batching.
- **Pagination:** Always paginate list endpoints (default limit 20).
- **Indexes:** Create indexes on foreign keys, workspace_id, and frequently filtered columns.
- **Query Profiling:** Log slow queries (>100ms) in development and staging.

**Example:**
```typescript
// ✗ BAD: N+1 query problem
const decks = await deckRepository.find({ workspaceId });
for (const deck of decks) {
  deck.theme = await themeRepository.findById(deck.themeId); // N queries!
}

// ✓ GOOD: Use eager loading
const decks = await deckRepository.find({ workspaceId })
  .leftJoinAndSelect('deck.theme', 'theme')
  .leftJoinAndSelect('deck.slides', 'slides')
  .leftJoinAndSelect('slides.blocks', 'blocks');
```

---

### Rule 9.2: Frontend Performance
- **Lazy Load Routes:** Use Next.js dynamic imports for code splitting.
- **Memoization:** Use `React.memo()` and `useMemo()` for expensive computations.
- **Debounce:** Debounce user input (typing, scrolling) before API calls.
- **Caching:** Cache API responses in React Query or SWR with appropriate TTL.

**Example:**
```typescript
// Lazy load editor component
const BlockEditor = dynamic(() => import('./BlockEditor'), { ssr: false });

// Use React Query with cache
export function useBlock(blockId: string) {
  return useQuery({
    queryKey: ['block', blockId],
    queryFn: () => fetch(`/api/blocks/${blockId}`).then(r => r.json()),
    staleTime: 5 * 60 * 1000, // 5 minutes
  });
}

// Debounce on slide title change
const [title, setTitle] = useState('');
const debouncedUpdate = useMemo(
  () => debounce((newTitle: string) => updateSlide({ title: newTitle }), 300),
  []
);

useEffect(() => {
  debouncedUpdate(title);
}, [title, debouncedUpdate]);
```

---

### Rule 9.3: SVG Rendering Performance
- **SVG Size:** Keep SVG files under 50KB.
- **Path Complexity:** Avoid excessive path segments (> 1000 points).
- **Animation Duration:** Limit animations to < 2 seconds; use GPU-accelerated properties (`transform`, `opacity` only).
- **No Layout Thrashing:** Avoid reading/writing DOM in tight loops.

---

### Rule 9.4: API Response Time Targets
- **Create/Update:** < 1 second (P95).
- **List/Query:** < 500ms (P95).
- **MCP Tool:** < 2 seconds (P95).
- **File Upload:** < 5 seconds for 10MB (P95).

---

## Deployment & Operations Rules

### Rule 10.1: Environment Configuration
```bash
# .env.local (dev)
DATABASE_URL=postgres://user:pass@localhost:5432/cms_dev
JWT_SECRET=dev-secret-key
S3_BUCKET=presentation-cms-dev
MCP_SERVER_PORT=3001

# .env.test
DATABASE_URL=postgres://user:pass@localhost:5432/cms_test
JWT_SECRET=test-secret-key
S3_BUCKET=presentation-cms-test

# Production: Use AWS Secrets Manager
```

---

### Rule 10.2: Database Migrations
- **Every schema change:** Create a new migration.
- **Migration naming:** `YYYYMMDDHHMMSS_description.sql`
- **Reversibility:** All migrations must be reversible (include rollback).
- **Testing:** Test migration on backup of prod data before applying.

**Example:**
```sql
-- migrations/20250115100000_add_animation_to_blocks.sql
BEGIN;

ALTER TABLE blocks ADD COLUMN animation JSONB;
COMMENT ON COLUMN blocks.animation IS 'Animation preset configuration: preset, delayMs, durationMs, trigger';

CREATE INDEX idx_blocks_has_animation ON blocks((animation IS NOT NULL));

COMMIT;

-- Rollback
-- BEGIN;
-- ALTER TABLE blocks DROP COLUMN animation;
-- DROP INDEX idx_blocks_has_animation;
-- COMMIT;
```

---

### Rule 10.3: Monitoring & Alerting
- **Error Rate:** Alert if API error rate > 1%.
- **Latency:** Alert if P95 response time > 2s.
- **Database:** Alert if connection pool exhausted or query slow (> 500ms).
- **Disk Space:** Alert if S3 bucket usage > 80% quota.
- **Deployment:** Log every deployment with version, timestamp, and changes.

---

### Rule 10.4: Backup & Recovery
- **Database:** Automated daily backups, retain 30 days, test recovery monthly.
- **S3 Assets:** Enable versioning, enable MFA delete protection.
- **Disaster Recovery:** Document RTO (4 hours) and RPO (1 hour).

---

### Rule 10.5: Deprecation Policy
- **Deprecated APIs:** Mark with `@deprecated` header and docs.
- **Sunset Timeline:** Provide 6+ months notice before removal.
- **Migration Guide:** Provide clear migration path for clients.

**Example:**
```typescript
/**
 * @deprecated Use createDeckV2 instead. Will be removed 2025-12-31.
 * Migration guide: https://docs.example.com/deprecation/createDeck
 */
@Post('decks')
@Deprecated()
async createDeckLegacy(@Body() input: CreateDeckInputLegacy) {
  // Convert legacy input to new format
  const newInput = convertLegacyInput(input);
  return this.createDeck(newInput);
}
```

---

## Appendix: Checklists

### Pre-Implementation Checklist
- [ ] Confirm tech stack with team.
- [ ] Set up monorepo structure.
- [ ] Create database schema and migrations.
- [ ] Define API + MCP tool schemas in Zod.
- [ ] Set up CI/CD pipeline (GitHub Actions).
- [ ] Configure linting, formatting, and testing.
- [ ] Create API documentation (Swagger/OpenAPI).
- [ ] Create MCP tool catalog and documentation.

### Pre-Phase Completion Checklist
- [ ] All acceptance criteria met.
- [ ] Test coverage ≥ target threshold.
- [ ] No critical security vulnerabilities (run SAST scan).
- [ ] API contract validated (no breaking changes to public APIs).
- [ ] MCP tools validated against schema.
- [ ] E2E tests passing.
- [ ] Documentation updated.
- [ ] Code review completed by ≥2 team members.

### Pre-Production Checklist
- [ ] Secrets rotated and moved to vault.
- [ ] Database backups tested and verified.
- [ ] Load testing completed (target: 100 concurrent users).
- [ ] Security audit completed (no OWASP Top 10 issues).
- [ ] Monitoring and alerting configured.
- [ ] Runbook created for on-call support.
- [ ] Rollback procedure documented and tested.
- [ ] Change log generated with all features and fixes.

---

**End of Implementation Rules**

This document is the source of truth for all implementation decisions. Any deviation from these rules must be documented in a GitHub issue with justification and approval from the team lead.
