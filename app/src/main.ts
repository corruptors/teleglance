/**
 * TeleGlance — Even Hub app entry point (phase 2b).
 *
 * Flow: load the digest (backend fetch, bundled snapshot as fallback)
 * -> wait for the Even App bridge -> create Screen 1 (the queue)
 * exactly once -> route glasses events along the screen chain:
 *   queue list tap   -> Screen 2 (item detail, rebuild)
 *   detail tap       -> Screen 3 (suggested reply draft, rebuild)
 *   draft tap        -> Screen 4 (send step — a labelled STUB that
 *                       sends nothing, rebuild)
 *   send-stub tap    -> back to Screen 1 (rebuild)
 *   double-tap (any) -> bridge.shutDownPageContainer(1)
 *                       (the documented exit contract: the system
 *                       shows its exit dialog; no custom exit UI)
 *
 * When no Even host is present (plain browser), the same content
 * renders into the DOM as a fallback/debug view.
 */
import {
  OsEventTypeList,
  StartUpPageCreateResult,
  formatEvenHubPageContainerValidationError,
  validateEvenHubPageContainer,
  waitForEvenAppBridge,
  type EvenAppBridge,
  type EvenHubEvent,
  type EvenHubPageContainerLike,
  type RebuildPageContainer,
} from "@evenrealities/even_hub_sdk";
import {
  buildDetailPage,
  buildDraftPage,
  buildQueuePage,
  buildQueueRebuild,
  buildSendStubPage,
  detailBody,
  draftBody,
  sendStubBody,
  type DigestData,
} from "./pages";
import { loadDigest } from "./data";

const statusEl = document.getElementById("status")!;
const fallbackEl = document.getElementById("fallback")!;

function log(line: string): void {
  statusEl.textContent += `\n${line}`;
  console.log(`[teleglance] ${line}`);
}

type Screen =
  | { kind: "queue" }
  | { kind: "detail"; index: number }
  | { kind: "draft"; index: number }
  | { kind: "sendstub"; index: number };
let screen: Screen = { kind: "queue" };
let transitioning = false;
/**
 * Last selection index reported by the host. The simulator host omits
 * currentSelectItemIndex on a click when the selection was never
 * scrolled (it starts at 0), so the click falls back to this.
 */
let lastIndex = 0;

/** The active digest (backend-fetched or the bundled snapshot). */
let digest: DigestData;

function validateOrLog(page: EvenHubPageContainerLike, label: string): boolean {
  const result = validateEvenHubPageContainer(page);
  if (result.valid) return true;
  log(`${label}: SDK validation failed: ${formatEvenHubPageContainerValidationError(result)}`);
  return false;
}

async function rebuild(
  bridge: EvenAppBridge,
  page: RebuildPageContainer,
  label: string,
  next: Screen,
): Promise<void> {
  if (transitioning) return;
  transitioning = true;
  try {
    if (!validateOrLog(page, label)) return;
    const ok = await bridge.rebuildPageContainer(page);
    log(`rebuildPageContainer(${label}) -> ${ok}`);
    if (ok) screen = next;
  } finally {
    transitioning = false;
  }
}

async function showQueue(bridge: EvenAppBridge, first: boolean): Promise<void> {
  if (first) {
    if (transitioning) return;
    transitioning = true;
    try {
      const page = buildQueuePage(digest);
      if (!validateOrLog(page, "queue")) return;
      const result = await bridge.createStartUpPageContainer(page);
      log(`createStartUpPageContainer -> ${StartUpPageCreateResult[result]} (${result})`);
      if (result === StartUpPageCreateResult.success) {
        screen = { kind: "queue" };
      }
    } finally {
      transitioning = false;
    }
    return;
  }
  await rebuild(bridge, buildQueueRebuild(digest), "queue", { kind: "queue" });
}

function showDetail(bridge: EvenAppBridge, index: number): Promise<void> {
  const item = digest.queue[index];
  if (!item) return Promise.resolve();
  return rebuild(bridge, buildDetailPage(item), `detail #${index}`, {
    kind: "detail",
    index,
  });
}

function showDraft(bridge: EvenAppBridge, index: number): Promise<void> {
  const item = digest.queue[index];
  if (!item) return Promise.resolve();
  return rebuild(bridge, buildDraftPage(item), `draft #${index}`, {
    kind: "draft",
    index,
  });
}

function showSendStub(bridge: EvenAppBridge, index: number): Promise<void> {
  const item = digest.queue[index];
  if (!item) return Promise.resolve();
  return rebuild(bridge, buildSendStubPage(item), `sendstub #${index}`, {
    kind: "sendstub",
    index,
  });
}

/** One tap on a text-capture screen (Screens 2–4): advance the chain. */
function onTextScreenTap(bridge: EvenAppBridge): void {
  if (screen.kind === "detail") void showDraft(bridge, screen.index);
  else if (screen.kind === "draft") void showSendStub(bridge, screen.index);
  else if (screen.kind === "sendstub") void showQueue(bridge, false);
}

async function exitApp(bridge: EvenAppBridge): Promise<void> {
  // Documented exit contract: double-tap on the root page calls
  // shutDownPageContainer(1) and the system shows its exit dialog.
  log("double-tap -> shutDownPageContainer(1)");
  await bridge.shutDownPageContainer(1);
}

/**
 * Event routing. Measured host behaviour (Even Hub simulator, phase 2a;
 * see BUILD-LOG): the simulator sends list/text events WITHOUT an
 * eventType — a list click is a bare listEvent carrying the container
 * and, once scrolled, currentSelectItemIndex — while a double-click
 * arrives as a sysEvent with eventType DOUBLE_CLICK_EVENT. A tap on a
 * text-capture page also arrives as a sysEvent, with eventType absent
 * (no textEvent is delivered); scroll on that page is silent. The real
 * host fills eventType per the PB model. The routing below therefore
 * treats a typeless list/text event as a click, treats a typeless
 * sysEvent on a text screen as that screen's tap, and honours typed
 * events exactly. Scroll events need no action either way: the
 * firmware moves the highlight / text natively and reports the
 * selection with the next tap.
 */
function onEvent(bridge: EvenAppBridge, event: EvenHubEvent): void {
  const list = event.listEvent;
  if (list) {
    log(
      `listEvent type=${list.eventType} index=${list.currentSelectItemIndex} ` +
        `raw=${JSON.stringify(event.jsonData ?? {})}`,
    );
    if (typeof list.currentSelectItemIndex === "number") {
      lastIndex = list.currentSelectItemIndex;
    }
    if (list.eventType === OsEventTypeList.DOUBLE_CLICK_EVENT) {
      void exitApp(bridge);
    } else if (
      (list.eventType === OsEventTypeList.CLICK_EVENT ||
        list.eventType === undefined) &&
      screen.kind === "queue"
    ) {
      void showDetail(bridge, lastIndex);
    }
    return;
  }
  const text = event.textEvent;
  if (text) {
    log(`textEvent type=${text.eventType} container=${text.containerName}`);
    if (text.eventType === OsEventTypeList.DOUBLE_CLICK_EVENT) {
      void exitApp(bridge);
    } else if (
      (text.eventType === OsEventTypeList.CLICK_EVENT ||
        text.eventType === undefined) &&
      screen.kind !== "queue"
    ) {
      onTextScreenTap(bridge);
    }
    return;
  }
  const sys = event.sysEvent;
  if (sys) {
    log(`sysEvent type=${sys.eventType}`);
    if (sys.eventType === OsEventTypeList.DOUBLE_CLICK_EVENT) {
      void exitApp(bridge);
    } else if (sys.eventType === undefined && screen.kind !== "queue") {
      // Simulator host: a tap on a text-capture page is delivered as a
      // typeless sysEvent (measured, phase 2a). On the real host the
      // same tap is a typed textEvent CLICK, handled above; typed
      // sysEvents (foreground, IMU, ...) never hit this.
      onTextScreenTap(bridge);
    }
  }
}

/** DOM fallback for a plain browser (no Even host): same data, clickable. */
function renderFallback(): void {
  const list = document.createElement("div");
  for (const item of digest.queue) {
    const row = document.createElement("div");
    row.className = "item";
    row.textContent = item.glance;
    row.addEventListener("click", () => {
      const pre = document.createElement("pre");
      pre.textContent =
        `${detailBody(item)}\n\n--- draft ---\n${draftBody(item)}` +
        `\n\n--- send ---\n${sendStubBody(item)}`;
      fallbackEl.replaceChildren(list, pre);
    });
    list.appendChild(row);
  }
  fallbackEl.replaceChildren(list);
}

async function main(): Promise<void> {
  const loaded = await loadDigest(log);
  digest = loaded.data;
  log(
    `TeleGlance phase 2b — digest from ${loaded.origin}: ` +
      `${digest.queue.length} queued, ${digest.counts.needs_you} need you, ` +
      `${digest.counts.handled} handled.`,
  );
  let bridge: EvenAppBridge | undefined;
  try {
    bridge = await Promise.race([
      waitForEvenAppBridge(),
      new Promise<undefined>((resolve) =>
        setTimeout(() => resolve(undefined), 10_000),
      ),
    ]);
  } catch (err) {
    log(`bridge error: ${String(err)}`);
  }
  if (!bridge) {
    log("no Even host detected — rendering the browser fallback view.");
    renderFallback();
    return;
  }
  log("Even bridge connected.");
  bridge.onEvenHubEvent((event) => onEvent(bridge!, event));
  await showQueue(bridge, true);
}

void main();
