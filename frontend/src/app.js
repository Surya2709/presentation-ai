import React, { useEffect, useMemo, useState } from "https://esm.sh/react@18.3.1";
import { createRoot } from "https://esm.sh/react-dom@18.3.1/client";

const API_BASE = "http://127.0.0.1:8000/api/v1";
const AUTH_HEADER = { Authorization: "Bearer dev-token" };

async function api(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...AUTH_HEADER,
      ...(options.headers || {}),
    },
  });
  const json = await res.json();
  if (!json.success) throw new Error(json.error?.message || "API request failed");
  return json.data;
}

function renderBlock(block) {
  if (block.type === "title") return React.createElement("h3", null, block.content?.text || "Untitled");
  if (block.type === "text") return React.createElement("p", null, block.content?.text || "");
  if (block.type === "card") {
    return React.createElement("div", null,
      React.createElement("h4", null, block.content?.title || "Card"),
      React.createElement("p", null, block.content?.description || "")
    );
  }
  if (block.type === "svg") {
    return React.createElement("div", {
      className: "svg-wrap",
      dangerouslySetInnerHTML: { __html: block.content?.svg || "<svg></svg>" },
    });
  }
  return React.createElement("pre", null, JSON.stringify(block.content || {}, null, 2));
}

function blockAnimationMeta(block, blockIndex = 0) {
  const anim = block?.animation || {};
  const preset = anim.preset;
  const durationMs = Math.max(200, Number(anim.durationMs ?? 700));
  let delayMs = Math.max(0, Number(anim.delayMs ?? 0));
  if (preset === "stagger-cards" && (anim.delayMs === undefined || anim.delayMs === null)) {
    delayMs = blockIndex * 120;
  }
  const classMap = {
    fade: "anim-fade",
    slide: "anim-slide",
    scale: "anim-scale",
    sequence: "anim-sequence",
    "stagger-cards": "anim-slide",
  };
  return {
    className: classMap[preset] || "",
    style: {
      "--dur": `${durationMs}ms`,
      "--delay": `${delayMs}ms`,
    },
  };
}

function renderSlideBlocks(slide, animated) {
  if (!slide) return React.createElement("p", null, "No slide to present");
  return React.createElement(
    React.Fragment,
    null,
    slide.blocks.map((b, i) => {
      const anim = animated ? blockAnimationMeta(b, i) : { className: "", style: {} };
      return React.createElement(
        "div",
        { key: b.id, className: `block ${anim.className}`.trim(), style: anim.style },
        renderBlock(b)
      );
    })
  );
}

function App() {
  const [decks, setDecks] = useState([]);
  const [selectedDeckId, setSelectedDeckId] = useState(null);
  const [deck, setDeck] = useState(null);
  const [mode, setMode] = useState("edit");
  const [status, setStatus] = useState("Ready");
  const [newDeckTitle, setNewDeckTitle] = useState("Intraday Trading Starter");
  const [newSlideLayout, setNewSlideLayout] = useState("title-and-content");
  const [newBlockType, setNewBlockType] = useState("text");
  const [newBlockText, setNewBlockText] = useState("Type your content");
  const [presentIndex, setPresentIndex] = useState(0);
  const [isFullscreen, setIsFullscreen] = useState(Boolean(document.fullscreenElement));

  const selectedSlide = useMemo(() => {
    if (!deck?.slides?.length) return null;
    return deck.slides[presentIndex] || deck.slides[0];
  }, [deck, presentIndex]);
  const progressPct = useMemo(() => {
    if (!deck?.slides?.length) return 0;
    return ((presentIndex + 1) / deck.slides.length) * 100;
  }, [deck, presentIndex]);

  async function refreshDecks() {
    const data = await api(`/decks?workspaceId=ws_demo&limit=100&offset=0`);
    setDecks(data.items || []);
    if (!selectedDeckId && data.items?.length) setSelectedDeckId(data.items[0].id);
  }

  async function refreshSelectedDeck(deckId) {
    if (!deckId) return;
    const data = await api(`/decks/${deckId}`);
    setDeck(data);
    setPresentIndex(0);
  }

  useEffect(() => {
    refreshDecks().catch((err) => setStatus(err.message));
  }, []);

  useEffect(() => {
    refreshSelectedDeck(selectedDeckId).catch((err) => setStatus(err.message));
  }, [selectedDeckId]);

  useEffect(() => {
    function onFsChange() {
      setIsFullscreen(Boolean(document.fullscreenElement));
    }
    document.addEventListener("fullscreenchange", onFsChange);
    return () => document.removeEventListener("fullscreenchange", onFsChange);
  }, []);

  async function createDeck() {
    try {
      setStatus("Creating deck...");
      const created = await api(`/decks`, {
        method: "POST",
        body: JSON.stringify({ workspaceId: "ws_demo", title: newDeckTitle }),
      });
      await refreshDecks();
      setSelectedDeckId(created.id);
      setStatus("Deck created");
    } catch (err) {
      setStatus(err.message);
    }
  }

  async function addSlide() {
    if (!deck) return;
    try {
      setStatus("Adding slide...");
      await api(`/decks/${deck.id}/slides`, {
        method: "POST",
        body: JSON.stringify({ layoutId: newSlideLayout }),
      });
      await refreshSelectedDeck(deck.id);
      setStatus("Slide added");
    } catch (err) {
      setStatus(err.message);
    }
  }

  async function addBlock() {
    if (!selectedSlide) return;
    try {
      setStatus("Adding block...");
      const payload = {
        type: newBlockType,
        slot: `slot_${Date.now()}`,
        content:
          newBlockType === "svg"
            ? { svg: '<svg viewBox="0 0 240 80"><rect x="8" y="30" width="24" height="40" fill="#2f6dff"/><rect x="44" y="20" width="24" height="50" fill="#2f6dff"/><rect x="80" y="10" width="24" height="60" fill="#2f6dff"/><text x="130" y="50" fill="#1b2d56" font-size="20">Trend</text></svg>' }
            : { text: newBlockText, title: newBlockText, description: newBlockText },
      };
      await api(`/slides/${selectedSlide.id}/blocks`, {
        method: "POST",
        body: JSON.stringify(payload),
      });
      await refreshSelectedDeck(deck.id);
      setStatus("Block added");
    } catch (err) {
      setStatus(err.message);
    }
  }

  async function publishDeck() {
    if (!deck) return;
    try {
      const out = await api(`/decks/${deck.id}/publish`, { method: "POST", body: JSON.stringify({}) });
      setStatus(`Published. Share token: ${out.shareToken}`);
      await refreshSelectedDeck(deck.id);
    } catch (err) {
      setStatus(err.message);
    }
  }

  async function toggleFullscreen() {
    try {
      if (!document.fullscreenElement) {
        await document.documentElement.requestFullscreen();
      } else {
        await document.exitFullscreen();
      }
    } catch (err) {
      setStatus(`Fullscreen failed: ${err.message}`);
    }
  }

  const stage = !deck
    ? React.createElement("p", null, "Select or create a deck")
    : React.createElement(
        React.Fragment,
        null,
        React.createElement("h3", null, deck.title),
        React.createElement(
          "div",
          { className: "row mode-tabs" },
          ["edit", "preview", "present"].map((m) =>
            React.createElement(
              "button",
              {
                key: m,
                onClick: () => setMode(m),
                className: mode === m ? "active" : "secondary",
              },
              m.toUpperCase()
            )
          ),
          React.createElement("button", { onClick: publishDeck }, "Publish"),
          React.createElement(
            "button",
            { className: "secondary", onClick: toggleFullscreen },
            isFullscreen ? "Exit Fullscreen" : "Fullscreen"
          )
        ),
        mode === "edit" &&
          React.createElement(
            React.Fragment,
            null,
            React.createElement(
              "div",
              { className: "row", style: { marginTop: "10px" } },
              React.createElement("select", { value: newSlideLayout, onChange: (e) => setNewSlideLayout(e.target.value) },
                React.createElement("option", { value: "title-and-content" }, "title-and-content"),
                React.createElement("option", { value: "title-and-3-cards" }, "title-and-3-cards")
              ),
              React.createElement("button", { onClick: addSlide }, "Add Slide"),
              React.createElement("select", { value: newBlockType, onChange: (e) => setNewBlockType(e.target.value) },
                React.createElement("option", { value: "title" }, "title"),
                React.createElement("option", { value: "text" }, "text"),
                React.createElement("option", { value: "card" }, "card"),
                React.createElement("option", { value: "svg" }, "svg")
              ),
              React.createElement("input", {
                value: newBlockText,
                onChange: (e) => setNewBlockText(e.target.value),
                placeholder: "Block content",
              }),
              React.createElement("button", { onClick: addBlock, disabled: !selectedSlide }, "Add Block")
            ),
            React.createElement("p", { className: "muted" }, `Slides: ${deck.slides.length}`)
          ),
        deck.slides.length > 0 &&
          React.createElement(
            "div",
            { className: "row", style: { marginBottom: "8px" } },
            React.createElement("button", {
              className: "secondary",
              onClick: () => setPresentIndex((v) => Math.max(0, v - 1)),
              disabled: presentIndex === 0,
            }, "Prev"),
            React.createElement("button", {
              className: "secondary",
              onClick: () => setPresentIndex((v) => Math.min(deck.slides.length - 1, v + 1)),
              disabled: presentIndex >= deck.slides.length - 1,
            }, "Next"),
            React.createElement("span", { className: "muted" }, `Slide ${presentIndex + 1}/${deck.slides.length}`)
          ),
        React.createElement(
          "div",
          { className: "slide" },
          selectedSlide
            ? React.createElement(
                React.Fragment,
                null,
                mode === "edit"
                  ? React.createElement("p", { className: "muted" }, `Layout: ${selectedSlide.layoutId}`)
                  : null,
                renderSlideBlocks(selectedSlide, false)
              )
            : React.createElement("p", null, "Add a slide to begin")
        )
      );

  const presentationStage = React.createElement(
    "div",
    { className: "slide" },
    selectedSlide
      ? React.createElement(
          React.Fragment,
          null,
          renderSlideBlocks(selectedSlide, true)
        )
      : React.createElement("p", null, "No slide to present")
  );

  if (mode === "present" || mode === "preview") {
    return React.createElement(
      "div",
      { className: "present-shell" },
      React.createElement("div", { className: "present-stage" }, presentationStage),
      React.createElement(
        "div",
        { className: "present-bottom" },
        React.createElement(
          "div",
          { className: "present-progress-track" },
          React.createElement("div", { className: "present-progress-fill", style: { width: `${progressPct}%` } })
        ),
        React.createElement(
          "div",
          { className: "row", style: { justifyContent: "space-between", background: "#0b1529", border: "1px solid #28406f", borderRadius: "10px", padding: "8px 10px" } },
          React.createElement("span", { className: "muted" }, deck ? `${deck.title} · ${mode.toUpperCase()}` : "Presentation"),
          React.createElement(
            "div",
            { className: "row" },
            React.createElement("span", { className: "muted" }, deck ? `Slide ${presentIndex + 1}/${deck.slides.length}` : ""),
            React.createElement("button", {
              className: "secondary",
              onClick: () => setPresentIndex((v) => Math.max(0, v - 1)),
              disabled: !deck || presentIndex === 0,
            }, "Back"),
            React.createElement("button", {
              className: "secondary",
              onClick: () => deck && setPresentIndex((v) => Math.min(deck.slides.length - 1, v + 1)),
              disabled: !deck || presentIndex >= deck.slides.length - 1,
            }, "Next"),
            React.createElement("button", { className: "secondary", onClick: toggleFullscreen }, isFullscreen ? "Exit Fullscreen" : "Fullscreen"),
            React.createElement("button", { className: "secondary", onClick: () => setMode("edit") }, "Edit")
          )
        )
      )
    );
  }

  return React.createElement(
    "div",
    { className: "app" },
    React.createElement("h1", null, "Presentation CMS Workspace"),
    React.createElement("p", { className: "muted" }, "Single-page edit, preview, and present experience."),
    React.createElement(
      "div",
      { className: "grid" },
      React.createElement(
        "div",
        { className: "panel" },
        React.createElement("h3", null, "Decks"),
        React.createElement(
          "div",
          { className: "row" },
          React.createElement("input", {
            value: newDeckTitle,
            onChange: (e) => setNewDeckTitle(e.target.value),
            placeholder: "Deck title",
          }),
          React.createElement("button", { onClick: createDeck }, "Create")
        ),
        React.createElement(
          "ul",
          { className: "list" },
          decks.map((d) =>
            React.createElement(
              "li",
              {
                key: d.id,
                className: selectedDeckId === d.id ? "active" : "",
                onClick: () => setSelectedDeckId(d.id),
              },
              React.createElement("div", null, d.title),
              React.createElement("div", { className: "muted" }, `${d.status} · ${d.id}`)
            )
          )
        )
      ),
      React.createElement(
        "div",
        { className: "panel" },
        stage
      )
    ),
    React.createElement("p", { className: "muted" }, `Status: ${status}`)
  );
}

createRoot(document.getElementById("root")).render(React.createElement(App));
