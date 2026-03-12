const gridContainer = document.getElementById("grid");
const fileInput = document.getElementById("file-input");
const loadSampleButton = document.getElementById("load-sample");
const clearButton = document.getElementById("clear");
const entriesTextarea = document.getElementById("entries");
const statusEl = document.getElementById("status");
const acrossCluesEl = document.getElementById("across-clues");
const downCluesEl = document.getElementById("down-clues");

let state = null;
let activeSlot = null;

function isLetter(value) {
  return /^[A-Za-z]$/.test(value);
}

function setStatus(message) {
  statusEl.textContent = message;
}

function keyFor(row, col) {
  return `${row},${col}`;
}

function isBlocked(row, col) {
  return state.blockedSet.has(keyFor(row, col));
}

function buildNumbering(rows, cols, blockedSet) {
  const numbering = new Map();
  let current = 1;

  for (let row = 0; row < rows; row += 1) {
    for (let col = 0; col < cols; col += 1) {
      if (blockedSet.has(keyFor(row, col))) {
        continue;
      }

      const startsAcross = col === 0 || blockedSet.has(keyFor(row, col - 1));
      const startsDown = row === 0 || blockedSet.has(keyFor(row - 1, col));

      if (startsAcross || startsDown) {
        numbering.set(keyFor(row, col), current);
        current += 1;
      }
    }
  }

  return numbering;
}

function buildSlots(rows, cols, blockedSet, numbering) {
  const across = [];
  const down = [];

  for (let row = 0; row < rows; row += 1) {
    for (let col = 0; col < cols; col += 1) {
      if (blockedSet.has(keyFor(row, col))) {
        continue;
      }

      const startsAcross = col === 0 || blockedSet.has(keyFor(row, col - 1));
      const startsDown = row === 0 || blockedSet.has(keyFor(row - 1, col));

      if (startsAcross) {
        let length = 0;
        let cursor = col;
        while (cursor < cols && !blockedSet.has(keyFor(row, cursor))) {
          length += 1;
          cursor += 1;
        }
        if (length > 1) {
          across.push({
            number: numbering.get(keyFor(row, col)),
            row,
            col,
            length,
            direction: "across",
          });
        }
      }

      if (startsDown) {
        let length = 0;
        let cursor = row;
        while (cursor < rows && !blockedSet.has(keyFor(cursor, col))) {
          length += 1;
          cursor += 1;
        }
        if (length > 1) {
          down.push({
            number: numbering.get(keyFor(row, col)),
            row,
            col,
            length,
            direction: "down",
          });
        }
      }
    }
  }

  return { across, down };
}

function updateEntriesView() {
  if (!state) {
    entriesTextarea.value = "";
    return;
  }

  const lines = [];
  for (let row = 0; row < state.rows; row += 1) {
    let line = "";
    for (let col = 0; col < state.cols; col += 1) {
      if (isBlocked(row, col)) {
        line += state.blackChar;
      } else {
        line += state.entries[row][col] || state.emptyChar;
      }
    }
    lines.push(line);
  }
  entriesTextarea.value = lines.join("\n");
}

function findSlotForCell(row, col, direction) {
  const slots = direction === "down" ? state.slots.down : state.slots.across;
  return slots.find((slot) => {
    if (direction === "across") {
      return slot.row === row && col >= slot.col && col < slot.col + slot.length;
    }
    return slot.col === col && row >= slot.row && row < slot.row + slot.length;
  });
}

function setActiveSlot(slot) {
  activeSlot = slot;

  document.querySelectorAll("#across-clues li, #down-clues li").forEach((item) => {
    item.classList.remove("active");
  });

  if (!activeSlot) {
    return;
  }

  const id = `clue-${activeSlot.direction}-${activeSlot.number}`;
  const item = document.getElementById(id);
  if (item) {
    item.classList.add("active");
  }
}

function focusNextCell(row, col) {
  for (let index = col + 1; index < state.cols; index += 1) {
    if (!isBlocked(row, index)) {
      const next = document.querySelector(`[data-row='${row}'][data-col='${index}']`);
      if (next) {
        next.focus();
      }
      return;
    }
  }
}

function handleCellFocus(event) {
  const input = event.target;
  const row = Number(input.dataset.row);
  const col = Number(input.dataset.col);

  const acrossSlot = findSlotForCell(row, col, "across");
  const downSlot = findSlotForCell(row, col, "down");
  setActiveSlot(acrossSlot || downSlot || null);
}

function handleCellInput(event) {
  const input = event.target;
  const row = Number(input.dataset.row);
  const col = Number(input.dataset.col);
  const value = input.value.trim();

  if (value === "") {
    state.entries[row][col] = "";
    updateEntriesView();
    return;
  }

  if (!isLetter(value)) {
    input.value = state.entries[row][col] || "";
    return;
  }

  const letter = value.toUpperCase();
  input.value = letter;
  state.entries[row][col] = letter;
  updateEntriesView();
  focusNextCell(row, col);
}

function handleCellKeyDown(event) {
  if (!state) {
    return;
  }

  const input = event.target;
  const row = Number(input.dataset.row);
  const col = Number(input.dataset.col);

  if (event.key === "Backspace" && input.value === "") {
    for (let index = col - 1; index >= 0; index -= 1) {
      if (!isBlocked(row, index)) {
        const prev = document.querySelector(`[data-row='${row}'][data-col='${index}']`);
        if (prev) {
          prev.focus();
        }
        return;
      }
    }
  }
}

function renderClues() {
  acrossCluesEl.replaceChildren();
  downCluesEl.replaceChildren();

  if (!state) {
    return;
  }

  const stripTrailingEnumeration = (text) => text.replace(/\s*\(([0-9,\-]+)\)\s*$/, "").trim();

  const appendClue = (targetEl, clue, direction) => {
    const item = document.createElement("li");
    item.id = `clue-${direction}-${clue.number}`;

    const clueText = state.clues[direction][String(clue.number)] || "";
    const displayText = clueText ? stripTrailingEnumeration(clueText) : "(no clue yet)";
    item.textContent = `${clue.number}. ${displayText} (${clue.length})`;
    targetEl.append(item);
  };

  state.slots.across.forEach((slot) => appendClue(acrossCluesEl, slot, "across"));
  state.slots.down.forEach((slot) => appendClue(downCluesEl, slot, "down"));
}

function renderGrid() {
  gridContainer.replaceChildren();

  if (!state) {
    gridContainer.style.gridTemplateColumns = "none";
    clearButton.disabled = true;
    renderClues();
    return;
  }

  gridContainer.style.gridTemplateColumns = `repeat(${state.cols}, 2rem)`;

  for (let row = 0; row < state.rows; row += 1) {
    for (let col = 0; col < state.cols; col += 1) {
      const blocked = isBlocked(row, col);

      if (blocked) {
        const blockedCell = document.createElement("div");
        blockedCell.className = "cell blocked";
        gridContainer.append(blockedCell);
        continue;
      }

      const wrap = document.createElement("div");
      wrap.className = "cell-wrap";

      const number = state.numbering.get(keyFor(row, col));
      if (number) {
        const numberEl = document.createElement("span");
        numberEl.className = "cell-number";
        numberEl.textContent = String(number);
        wrap.append(numberEl);
      }

      const cell = document.createElement("input");
      cell.type = "text";
      cell.maxLength = 1;
      cell.className = "cell";
      cell.dataset.row = String(row);
      cell.dataset.col = String(col);
      cell.value = state.entries[row][col];
      cell.addEventListener("focus", handleCellFocus);
      cell.addEventListener("input", handleCellInput);
      cell.addEventListener("keydown", handleCellKeyDown);
      wrap.append(cell);
      gridContainer.append(wrap);
    }
  }

  clearButton.disabled = false;
  renderClues();
  updateEntriesView();
}

function normalizeClues(payloadClues) {
  const clues = { across: {}, down: {} };
  if (!payloadClues || typeof payloadClues !== "object") {
    return clues;
  }

  for (const direction of ["across", "down"]) {
    const section = payloadClues[direction];
    if (!section || typeof section !== "object") {
      continue;
    }

    for (const [key, value] of Object.entries(section)) {
      clues[direction][key] = typeof value === "string" ? value : "";
    }
  }

  return clues;
}

function normalizePayload(payload) {
  if (typeof payload !== "object" || payload === null) {
    throw new Error("Invalid JSON payload");
  }

  const rows = Number(payload.rows);
  const cols = Number(payload.cols);
  const blackChar = payload.black_char || "#";
  const emptyChar = payload.empty_char || "_";

  if (!Number.isInteger(rows) || !Number.isInteger(cols) || rows <= 0 || cols <= 0) {
    throw new Error("Payload must include positive integer rows and cols");
  }

  const blocked = Array.isArray(payload.blocked) ? payload.blocked : [];
  const blockedSet = new Set();

  for (const pair of blocked) {
    if (!Array.isArray(pair) || pair.length !== 2) {
      continue;
    }
    const row = Number(pair[0]);
    const col = Number(pair[1]);
    if (!Number.isInteger(row) || !Number.isInteger(col)) {
      continue;
    }
    if (row < 0 || col < 0 || row >= rows || col >= cols) {
      continue;
    }
    blockedSet.add(keyFor(row, col));
  }

  if (blockedSet.size === 0 && Array.isArray(payload.grid)) {
    payload.grid.forEach((line, row) => {
      if (typeof line !== "string") {
        return;
      }
      for (let col = 0; col < Math.min(line.length, cols); col += 1) {
        if (line[col] === blackChar) {
          blockedSet.add(keyFor(row, col));
        }
      }
    });
  }

  const numbering = buildNumbering(rows, cols, blockedSet);
  const slots = buildSlots(rows, cols, blockedSet, numbering);
  const clues = normalizeClues(payload.clues);

  const entries = Array.from({ length: rows }, () => Array.from({ length: cols }, () => ""));

  return { rows, cols, blackChar, emptyChar, blockedSet, entries, numbering, slots, clues };
}

function loadPayload(payload, source = "JSON") {
  state = normalizePayload(payload);
  activeSlot = null;
  renderGrid();
  setStatus(`Loaded ${source}: ${state.rows} x ${state.cols}`);
}

async function loadSample() {
  try {
    const response = await fetch("cleaned_grid.json", { cache: "no-store" });
    if (!response.ok) {
      throw new Error(`HTTP ${response.status}`);
    }
    const payload = await response.json();
    loadPayload(payload, "cleaned_grid.json");
  } catch (error) {
    setStatus(`Could not load sample: ${error.message}`);
  }
}

fileInput.addEventListener("change", async (event) => {
  const file = event.target.files?.[0];
  if (!file) {
    return;
  }

  try {
    const text = await file.text();
    const payload = JSON.parse(text);
    loadPayload(payload, file.name);
  } catch (error) {
    setStatus(`Could not parse JSON file: ${error.message}`);
  }
});

loadSampleButton.addEventListener("click", () => {
  loadSample();
});

clearButton.addEventListener("click", () => {
  if (!state) {
    return;
  }

  for (let row = 0; row < state.rows; row += 1) {
    for (let col = 0; col < state.cols; col += 1) {
      if (!isBlocked(row, col)) {
        state.entries[row][col] = "";
      }
    }
  }

  renderGrid();
});
