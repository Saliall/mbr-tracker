const assert = require("node:assert/strict");
const { execFileSync } = require("node:child_process");
const { pathToFileURL } = require("node:url");
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || "playwright");
const replay = JSON.parse(execFileSync(process.env.PYTHON || "python", ["-c", String.raw`
import json
from tests.fixtures import allin
from tests.test_decision_state import archive
from tests.test_hand_replay import replay
names = ["Hero", "S", "B", "A", "C", "D", "E", "F", "G"]
raw = archive(dict.fromkeys(names, 200), "\n".join(f"{n}: folds" for n in names[3:] + names[:2]), 30, winner="B")
print(json.dumps({"BR1": replay(allin()), "BR9": replay(raw)}))
`], {encoding: "utf8"}));

(async () => {
  const browser = await chromium.launch({executablePath: process.env.CHROMIUM || undefined});
  try {
    const page = await browser.newPage({ viewport: {width: 1280, height: 900} });
    page.setDefaultTimeout(5000);
    const errors = [];
    page.on("pageerror", e => errors.push(e.stack));
    const requested = [];
    await page.exposeFunction("recordReplayRequest", id => requested.push(id));
    await page.addInitScript((data) => {
      try { localStorage.setItem("mbr-language", "en"); } catch {}
      // Only the Qt transport is simulated. Frames come from the Python adapter.
      globalThis.qt = {webChannelTransport: {}};
      const rows = Object.entries(data).map(([id, hand]) => ({
        id, played: "2026/01/01 00:00:00", position: "BTN", effective_bb: 10,
        cards: [], board: [], net: 0, ev: 0, bb: hand.bb, ev_status: "", buyin: "1", level: 1, tournament: "1", stage: hand.stage??"rush", seats: 5
      }));
      const report = {
        totals: {rush: rows.length, final: 0}, choices: ["1"], database: "Synthetic fixture",
        volume: [rows.length], rows, stats: [], graph: [[0,0,0], [rows.length,0,0]], path: "", needs: false,
        summary: {n: rows.length, chips: 0, ev: 0, bb100: 0, evbb100: 0, unresolved: 0}
      };
      const explorer = {n: rows.length, positions: [], stats: {}, lines: {}, trend: null,
        graph: report.graph, summary: report.summary, volume: report.volume};
      const append = HTMLHeadElement.prototype.append;
      HTMLHeadElement.prototype.append = function(...children) {
        const script = children.find(node => node.src === "qrc:///qtwebchannel/qwebchannel.js");
        if (!script) return append.apply(this, children);
        globalThis.QWebChannel = function(_, init) {
          let onResult;
          init({objects: {tracker: {
            result: {connect: cb => { onResult = cb; }},
            send: async request => {
              const [id, type, payload] = JSON.parse(request);
              if (type === "replay") await globalThis.recordReplayRequest(payload);
              let response=report;
              if(type==="replay")response=data[payload];
              if(type==="explore")response=payload?.page?{rows,count:rows.length}:
                payload?.transitions?{metrics:{},placements:{},stack_places:{rows:[],missing_start:0}}:explorer;
              onResult(JSON.stringify([id, response, ""]));
            },
          }}});
        };
        queueMicrotask(() => script.onload());
      };
    }, replay);

    await page.goto(pathToFileURL("dist/index.html").href + "#desktop");
    const button = name => page.getByRole("button", {name, exact:true});
    try { await page.getByRole("navigation",{name:"Workspace"}).getByRole("button",{name:"Hands",exact:true}).click(); }
    catch (error) { console.error(errors, (await page.locator("body").innerText()).slice(0, 1000)); throw error; }
    await button("Replay BR1").click();
    const pot = page.getByLabel("Current pot");
    await pot.waitFor();
    assert.equal(await pot.innerText(), "0 chips");
    assert.equal(await page.locator("[data-replay-seat]").count(), 5);
    assert.equal(await page.getByLabel("Hero cards").locator(".card").count(), 0);
    assert(await button("First step").isDisabled());
    await button("Next").click();
    assert.equal(await pot.innerText(), "4 chips");
    await button("BB").click();
    assert.equal(await pot.innerText(), "0.2 BB");
    await button("Previous").click();
    assert.equal(await pot.innerText(), "0 BB");
    await page.locator(".hr-event").filter({hasText: "Raises"}).last().click();
    assert(await page.locator(".hr-all-in").count() > 0);
    assert(await page.locator(".is-folded").count() > 0);
    await button("Last step").click();
    assert.equal(await page.getByLabel("Board").locator(".card").count(), 5);
    assert.equal(await page.getByLabel("Hero cards").locator(".card").count(), 2);
    assert(await button("Next").isDisabled());
    await button("First step").click();
    assert.equal(await page.getByLabel("Board").locator(".card").count(), 0);
    await button("Source").click();
    assert.match(await page.locator(".replay pre").innerText(), /Poker Hand #BR1/);
    await button("Table").click();
    assert.equal(await pot.innerText(), "0 BB");
    await page.getByLabel("Archived hand ID").fill("BR9");
    await button("Open hand").click();
    await pot.waitFor();
    assert.equal(await page.locator("[data-replay-seat]").count(), 9);
    assert.equal(await pot.innerText(), "0 chips");
    await page.setViewportSize({width:390,height:844});
    const boxes = await page.locator("[data-replay-seat]").evaluateAll(seats => seats.map(seat => {
      const {x,y,right,bottom}=seat.getBoundingClientRect();
      return {x,y,right,bottom};
    }));
    assert(boxes.every(box => box.x >= 0 && box.right <= 390), "seats fit horizontally");
    assert(boxes.every((a, i) => boxes.slice(i+1).every(b =>
      a.right <= b.x || b.right <= a.x || a.bottom <= b.y || b.bottom <= a.y
    )), "seats do not overlap");
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), 390);
    if (process.env.REPLAY_SCREENSHOT) await page.screenshot({path: process.env.REPLAY_SCREENSHOT, fullPage: true});
    assert.deepEqual(requested, ["BR1", "BR9"]);
    assert.deepEqual(errors, []);
    console.log("Hand Replayer browser smoke passed (5 & 9 seats, mobile layout, navigation, units, cards, source)");
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exitCode = 1; });
