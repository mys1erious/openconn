# React Flow + openconn — Demo Concept

A visual workflow builder where each openconn connector action is a draggable node.
Users wire nodes together on a canvas, configure params via a side panel, and run the workflow.

This is the best possible demo for openconn because it makes the connector catalogue tangible —
every new connector you add immediately shows up as a new draggable node type.

---

## What it looks like

```
[Trigger: Manual]
        ↓
[Google Drive: list_files]  ← params panel: query="report", max_results=5
        ↓
[Slack: send_message]       ← params panel: channel="#reports", text={{prev.files[0].name}}
```

The canvas is React Flow. The backend is a thin FastAPI server that calls openconn.

---

## Stack

| Layer | Tech |
|---|---|
| Canvas | React Flow |
| Frontend | React + TypeScript (Vite) |
| Backend | FastAPI + openconn |
| State | Zustand (node/edge state) |
| Styling | Tailwind |

---

## How the schema drives the UI

`ConnectorRegistry.all_definitions()` returns every connector's actions with full param schemas.
The frontend fetches this once on load and uses it to:

1. **Populate the node palette** — one entry per action (`slack / send_message`, `google_drive / list_files`, etc.)
2. **Render the params panel** — each `ActionParam` maps to a form field:
   - `type: "string"` → `<input type="text">`
   - `type: "boolean"` → `<Switch />`
   - `type: "integer"` → `<input type="number">`
   - `type: "object"` / `type: "array"` → JSON textarea
3. **Show output fields** — `output_schema` keys appear as typed handles on the node's output port, so users can wire `files[0].name` into the next node's `text` param

This means **adding a connector to openconn automatically adds a node type to the demo** — zero frontend changes needed.

---

## Data flow

### Node shape (frontend state)
```ts
type WorkflowNode = {
  id: string
  connector_key: string        // "slack"
  action_key: string           // "send_message"
  params: Record<string, any>  // {"channel": "#general", "text": "{{prev.text}}"}
  credentials_id: string       // references a stored credential set
}
```

### Execution (backend)
```
POST /run
{
  "nodes": [...],
  "edges": [...],   // defines execution order
  "credentials": { "slack": {...}, "google_drive": {...} }
}
```

Backend topologically sorts the graph, executes each node via `connector.execute_action()`,
passes `ActionResult.data` from each node as template context for downstream nodes.

### Template binding
Simple `{{prev.files}}` / `{{prev.ts}}` interpolation — replace with values from the
upstream node's `ActionResult.data` before calling `execute_action`.

---

## Backend — what to build

```
demo/
├── main.py          # FastAPI app
├── runner.py        # graph executor (topo sort + execute_action loop)
└── credentials.py   # in-memory credential store for the demo (not production)
```

### `GET /schema`
Returns `ConnectorRegistry.all_definitions()` — the frontend fetches this to build the palette and param forms.

### `POST /run`
Accepts the node/edge graph + credentials, runs it, streams back node results via SSE or returns final dict.

### `POST /test-connection`
`{ connector_key, credentials }` → calls `connector.test_connection(credentials)` → `{ ok: true/false }`.

---

## Frontend — what to build

```
demo-frontend/
├── src/
│   ├── nodes/
│   │   ├── ConnectorNode.tsx    # generic node renderer (reads schema for handles + label)
│   │   └── TriggerNode.tsx     # manual trigger (start button)
│   ├── panels/
│   │   └── ParamsPanel.tsx     # right sidebar — dynamic form from ActionParam[]
│   ├── store/
│   │   └── workflow.ts         # Zustand store for nodes + edges
│   └── App.tsx                 # ReactFlow canvas + palette sidebar
```

`ConnectorNode.tsx` is the only node component needed — it reads the action schema and renders
itself generically. No per-connector component.

---

## Credential UX for the demo

Keep it simple — a modal per connector with a form generated from `credential_schema`.
Store credentials in React state only (cleared on refresh). The demo is not a product.

---

## What makes this a great demo for star-farming

- **Visual** — screenshots and a GIF of wiring nodes will get shared on Twitter/HN
- **Self-documenting** — the schema-driven UI means it always reflects the current connector catalogue
- **Runnable locally** — `uv run python demo/main.py` + `npm run dev` is a 2-command setup
- **Shows the value prop immediately** — drag Slack + Drive nodes, wire them, click Run, it works

---

## Rough implementation order

1. FastAPI backend with `/schema` and `/run` (no frontend yet) — validate runner logic
2. React Flow canvas with hardcoded test nodes — validate the visual layer
3. Wire `/schema` to the palette — connector nodes appear automatically
4. Wire `/run` to the Run button — executions work end-to-end
5. Params panel with dynamic form rendering
6. Template binding (`{{prev.key}}`) for node-to-node data passing
7. SSE streaming so the canvas shows node status in real time (running → done → error)
8. Record a GIF, write a README, publish
