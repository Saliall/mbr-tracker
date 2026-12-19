const assert = require("node:assert/strict");
const { spawn } = require("node:child_process");
const { createInterface } = require("node:readline");
const { mkdirSync } = require("node:fs");
const { pathToFileURL } = require("node:url");
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || "playwright");

(async () => {
  const backend = spawn(process.env.PYTHON || "python", ["-m", "scripts.ui-smoke-backend"], {stdio: ["pipe", "pipe", "inherit"]});
  const replies = new Map();
  let ready;
  const startup = new Promise((resolve, reject) => {
    ready = resolve;
    backend.on("error", reject);
    backend.on("exit", code => reject(new Error("Fixture backend exited: " + code)));
  });
  createInterface({input: backend.stdout}).on("line", line => {
    const message = JSON.parse(line);
    if (message.ready) { ready(); return; }
    replies.get(message[0])?.(message);
    replies.delete(message[0]);
  });
  let next = 0, browser;
  try {
    await startup;
    browser = await chromium.launch({executablePath: process.env.CHROMIUM || undefined});
    const page = await browser.newPage({viewport: {width:1366,height:768}});
    page.setDefaultTimeout(7000);
    const errors = [];
    page.on("pageerror", error => errors.push(error.message));
    await page.exposeFunction("archiveRequest", ([id,type,payload]) => new Promise(resolve => {
      const key = ++next;
      replies.set(key, ([,value,error]) => {
        // Delay the deliberately empty filter reply while a newer scope can finish first.
        if(type==="report" && payload?.level==="123") setTimeout(()=>resolve([id,value,error]),550);
        else resolve([id,value,error]);
      });
      backend.stdin.write(JSON.stringify([key,type,payload]) + "\n");
    }));
    await page.addInitScript(() => {
      globalThis.qt = {webChannelTransport:{}};
      const append = HTMLHeadElement.prototype.append;
      HTMLHeadElement.prototype.append = function(...children) {
        const script = children.find(node => node.src === "qrc:///qtwebchannel/qwebchannel.js");
        if (!script) return append.apply(this, children);
        globalThis.QWebChannel = function(_, init) {
          let deliver;
          init({objects:{tracker:{
            result:{connect:handler => {deliver=handler;}},
            send: async request => deliver(JSON.stringify(await globalThis.archiveRequest(JSON.parse(request)))),
          }}});
        };
        queueMicrotask(() => script.onload());
      };
    });
    await page.goto(pathToFileURL("dist/index.html").href + "#desktop");
    const button = name => page.getByRole("button",{name,exact:true});
    const nav = name => page.getByRole("navigation",{name:"Workspace"}).getByRole("button",{name,exact:true});
    await nav("Overview").waitFor();
    assert.equal(await page.locator("aside").count(), 0);
    await page.getByLabel("Buy-in",{exact:true}).selectOption("1");
    await button("Apply").click();
    await nav("Positions").click();
    assert.equal(await page.getByLabel("Buy-in",{exact:true}).inputValue(), "1");
    await button("Final").click();
    assert.equal(await page.getByLabel("Buy-in",{exact:true}).inputValue(), "1");
    if(process.env.BETA_ROUTE_ONLY) {
      await button("Clear").click();
      await nav("Hands").click();
      await button("Replay BR900").click();
      await page.locator(".replay .hr-felt").waitFor();
      assert.equal(await page.locator("[data-replay-seat]").count(), 9);
      return;
    }
    if(process.env.BETA_SCOPE_ONLY) {
      await button("Rush").click();
      await nav("Hands").click();
      await page.locator(".tracker-hands tbody tr").first().waitFor();
      await page.getByLabel("Blind level",{exact:true}).fill("123");
      await button("Apply").click();
      assert.equal(await page.locator(".tracker-hands tbody tr").count(),0,"old rows must disappear while new filters load");
      return;
    }
    assert.deepEqual(errors, []);
    if (process.env.SMOKE_STAGE === "shell") return;
    const directory = process.env.UI_SCREENSHOTS || "screens";
    mkdirSync(directory,{recursive:true});
    await button("Clear").click();
    for (const [width,height] of [[1366,768],[1920,1080]]) {
      await page.setViewportSize({width,height});
      for (const [label,selector,file] of [
        ["Overview",".metric","overview"],["Graphs",".desktop-graph .plotSvg","graphs"],
        ["Positions",".position-grid tfoot","positions"],["Player Profile",".pp-summary","profile"],
        ["Tournaments",".tournament-index tbody tr","tournaments"],["Rush → Final",".flow-analysis","transition"],
        ["Hands",".tracker-hands tbody tr","hands"],["Replayer",".replay .hr-felt","replayer"],
        ["Decision Analysis",".night-workbench","decision"],["Settings",".settings","settings"],
      ]) {
        await button("Rush").click();
        await nav(label).click();
        await page.locator(selector).first().waitFor();
        assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), width, label + ": document overflow");
        if(label==="Positions") {
          const row = await page.locator(".position-grid tbody tr").first().boundingBox();
          assert(row.height >= 24 && row.height <= 28, "Position row height");
          await page.locator(".archive-history tbody tr").first().waitFor();
          assert(await page.locator(".position-grid td.positive").count());
          assert(await page.locator(".position-grid td.negative").count());
          await button("Stats Explorer").click();
          const stats = page.getByRole("dialog",{name:"Stats Explorer"});
          await stats.getByTitle("Event hands").first().click();
          await page.getByText("Hand list only:",{exact:false}).waitFor();
          await page.getByText("Hand list only:",{exact:false}).click();
          await page.locator(".archive-history tbody tr").first().waitFor();
        }
        if(label==="Graphs") {
          const plot = await page.locator(".desktop-graph .plot").boundingBox();
          assert(plot.width > width * .8 && plot.height > height * .54, "Graph must fill the workspace");
        }
        await page.mouse.move(width - 1, height - 1);
        await page.screenshot({path: directory + "/" + width + "x" + height + "-" + file + ".png"});
      }
      await button("Final").click();
      await nav("Hands").click();
      await button("Replay BR900").click();
      await page.locator(".replay .hr-felt").waitFor();
      assert.equal(await page.locator("[data-replay-seat]").count(), 9);
      assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth),width,"Final table overflow");
      const controls = await page.getByRole("group",{name:"Playback controls"}).boundingBox();
      assert(controls && controls.y + controls.height <= height,"Final playback controls must fit on the desktop");
      await page.screenshot({path: directory + "/" + width + "x" + height + "-final-replay.png"});
    }
    await nav("Tournaments").click();
    await page.getByLabel("Tournament ID",{exact:true}).fill("1");
    await page.locator(".tournament-index").getByRole("button",{name:"1",exact:true}).click();
    await page.getByText("Tournament 1 · all recorded hands").waitFor();
    await button("Replay BR900").click();
    await page.locator(".replay .hr-felt").waitFor();
    assert.equal(await page.locator("[data-replay-seat]").count(), 9);
    await button("Back to Tournaments").click();
    assert(await page.getByRole("heading",{name:"Tournaments",exact:true}).isVisible());
    await nav("Rush → Final").click();
    await page.getByLabel("Tournament ID",{exact:true}).fill("1");
    await page.locator(".flow-analysis").getByRole("button",{name:"1",exact:true}).click();
    await button("Replay BR1").click();
    await page.locator(".replay .hr-felt").waitFor();
    assert.equal(await page.locator("[data-replay-seat]").count(), 5);
    assert(await page.getByRole("button",{name:"Rush",pressed:true}).isVisible());
    await button("Final").click();
    await nav("Graphs").click();
    await page.locator(".desktop-graph .plotSvg").waitFor();
    await nav("Hands").click();
    await button("BR900").click();
    await page.getByText("Poker Hand #BR900",{exact:false}).first().waitFor();
    await button("Replay BR900").click();
    await page.locator(".replay .hr-felt").waitFor();
    await button("Back to Hands").click();
    await button("Rush").click();
    const search = page.locator(".tracker-hands input[type=search], .tracker-hands .search input").first();
    await search.fill("BR1");
    await button("Replay BR1").click();
    await page.locator(".replay .hr-felt").waitFor();
    assert.equal(await page.locator("[data-replay-seat]").count(), 5);
    await nav("Hands").click();
    await page.locator(".tracker-hands tbody tr").first().waitFor();
    await page.getByLabel("Blind level",{exact:true}).fill("123");
    await button("Apply").click();
    assert.equal(await page.locator(".tracker-hands tbody tr").count(),0,"stale Rush rows during filter change");
    await page.getByLabel("Blind level",{exact:true}).fill("");
    await button("Apply").click();
    await page.locator(".tracker-hands tbody tr").first().waitFor();
    await page.waitForTimeout(600);
    assert(await page.locator(".tracker-hands tbody tr").count(),"late empty response replaced current rows");

    await nav("Tournaments").click();
    await page.getByLabel("Tournament ID",{exact:true}).fill("1");
    await page.locator(".tournament-index").getByRole("button",{name:"1",exact:true}).click();
    await button("Replay BR1").click();
    await button("Last step").click();
    await page.getByLabel("Hero cards").getByText("A",{exact:false}).first().waitFor();
    await page.getByLabel("Buy-in",{exact:true}).selectOption("1");
    await button("Final").click();
    assert.equal(await page.locator(".replay .hr-felt").count(),0,"Rush replay leaked into Final scope");
    await button("Rush").click();
    await page.getByLabel("Archived hand ID").fill("BR1");
    await button("Open hand").click();
    await button("Last step").click();
    assert.match(await page.getByLabel("Hero cards").innerText(),/A/);
    await page.getByTitle("Manage databases").click();
    const databases = page.getByRole("dialog",{name:"Databases"});
    await databases.getByRole("button",{name:"Beta alternate",exact:true}).click();
    await databases.getByRole("button",{name:"Switch",exact:true}).click();
    await page.getByText("Beta alternate",{exact:true}).waitFor();
    assert.equal(await page.getByLabel("Buy-in",{exact:true}).inputValue(),"1","draft survives active DB switch");
    await page.locator(".replay .hr-felt").waitFor();
    await button("Last step").click();
    const alternateHero = page.getByLabel("Hero cards");
    assert.match(await alternateHero.innerText(),/K/,"overlapping BR1 must be reloaded from the new DB");
    assert.doesNotMatch(await alternateHero.innerText(),/A/);
    await page.getByTitle("Manage databases").click();
    await databases.getByRole("button",{name:"Main",exact:true}).click();
    await databases.getByRole("button",{name:"Switch",exact:true}).click();
    await page.getByText("Main",{exact:true}).waitFor();
    await button("Import hands").click();
    await page.getByText("duplicates: 48",{exact:false}).waitFor();
    assert.deepEqual(errors, []);
    console.log("Beta smoke passed at 1366×768 and 1920×1080: archive, both replays, filter race, database switch, imports");
  } finally { if(browser) await browser.close(); backend.stdin.end(); }
})().catch(error => { console.error(error); process.exitCode = 1; });
