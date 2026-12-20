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
    await page.addInitScript((russian) => {
      try { if(!russian && !localStorage.getItem("mbr-language")) localStorage.setItem("mbr-language", "en"); } catch {}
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
    }, !!process.env.SMOKE_RUSSIAN);
    await page.goto(pathToFileURL("dist/index.html").href + "#desktop");
    const button = name => page.getByRole("button",{name,exact:true});
    const nav = name => page.getByRole("navigation",{name:"Workspace"}).getByRole("button",{name,exact:true});

    if (process.env.SMOKE_RESEARCH) {
      const dict=require("./src/catalogue.json");
      const ru=!!process.env.SMOKE_RUSSIAN;
      const T=k=>ru?(dict[k]??k):k;
      const tab=name=>page.locator(`nav button[data-workspace="${name}"]`);
      const btn=name=>button(T(name));
      const directory=process.env.UI_SCREENSHOTS || "screens";
      mkdirSync(directory,{recursive:true});
      const research=page.locator(".research-panel");
      const active=page.locator(".research-active");
      for(const [w,h] of [[1366,768],[1920,1080]]) {
        const file=`${directory}/${w}x${h}-${ru?"ru":"en"}`;
        await page.setViewportSize({width:w,height:h});
        await button("Final").click();
        await tab("Positions").click();
        await btn("Clear").click();
        await research.locator("summary").click();
        const grid=research.getByRole("group",{name:T("Starting-hand matrix")});
        assert.equal(await grid.getByRole("button").count(),169);
        await btn("Select all hands").click();
        assert.equal(await grid.getByRole("button",{pressed:true}).count(),169);
        await btn("Clear matrix").click();
        await button("AA").click();
        await research.getByLabel(T("Players dealt in"),{exact:true}).selectOption("2");
        await research.getByLabel(T("Street seen"),{exact:true}).selectOption("river");
        await research.getByLabel(T("Postflop action"),{exact:true}).selectOption("calls");
        await research.getByLabel(T("Filter preset name")).fill("Alpha 7 test");
        await btn("Save filter preset").click();
        await page.screenshot({path:file+"-filters.png"});
        await btn("Apply hand filters").click();
        const history=page.locator(".position-hands");
        const replay=history.locator(".replay-shortcut");
        await history.locator("tbody tr").filter({hasText:"BR9900"}).waitFor();
        const n=await replay.count();
        assert(n>0&&n<8,"filter must shrink the entire sample");
        assert.equal(Number((await page.locator(".position-grid tfoot td").first().innerText()).trim()),n);
        assert.equal(await active.getByRole("button").count(),4);
        await page.screenshot({path:file+"-filtered-positions.png"});
        await page.locator('.position-grid tfoot [data-stat-drill="VPIP"]').click();
        await history.getByRole("button",{name:T("Opportunities"),exact:true}).click();
        await history.getByRole("button",{name:T("Close drill"),exact:true}).click();
        await replay.filter({has:page.locator("svg")}).first().waitFor();
        await history.locator("tbody tr").filter({hasText:"BR9900"}).locator(".replay-shortcut").click();
        await btn("Jump to supported decision").click();
        await btn("Analyze Final decision").click();
        await page.locator(".decision-seat").first().waitFor();
        await btn("Back to replayer").click();
        await page.getByRole("button",{name:T("Back to")+" "+T("Positions"),exact:true}).click();
        assert.equal(await replay.count(),n);
        await tab("Graphs").click();
        await page.locator(".plotSvg").waitFor();
        const graph=page.locator(".graph-workbench");
        assert.match(await graph.innerText(),new RegExp("(^|\\s)"+n+"\\s"));
        if ((await page.locator(".integrated-history").getAttribute("open"))===null) await page.locator(".integrated-history > summary").click();
        await page.locator(".integrated-history .replay-shortcut").first().waitFor();
        await page.screenshot({path:file+"-graphs-history.png"});
        await active.getByRole("button").first().click();
        assert.equal(await active.getByRole("button").count(),3);
        await btn("Clear").click();
        await tab("Player Profile").click();
        await research.locator("summary").click();
        await research.getByLabel(T("Load filter preset"),{exact:true}).selectOption("Alpha 7 test");
        await btn("Apply hand filters").click();
        await page.locator(".pp-summary").waitFor();
        await page.screenshot({path:file+"-profile.png"});
        assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth),w);
      }
      assert.deepEqual(errors,[]);
      console.log("Research filters, matrix presets, shared scopes and replay round trip passed.");
      return;
    }

    if (process.env.SMOKE_RUSSIAN) {
      const catalogue = require("./src/catalogue.json");
      const ru = value => catalogue[value] || value;
      const navBtn = name => page.locator(`nav button[data-workspace="${name}"]`);
      const directory = process.env.UI_SCREENSHOTS || "screens";
      mkdirSync(directory,{recursive:true});
      await navBtn("Settings").click();
      const language = page.getByLabel(ru("Language"),{exact:true});
      assert.equal(await language.inputValue(),"ru","fresh profile must default to Russian");
      await language.selectOption("en");
      await page.reload();
      assert.equal(await navBtn("Overview").innerText(),"Overview");
      await navBtn("Settings").click();
      await page.getByLabel("Language",{exact:true}).selectOption("ru");
      await page.reload();
      assert.equal(await navBtn("Overview").innerText(),ru("Overview"));
      for(const [width,height] of [[1366,768],[1920,1080]]) {
        await page.setViewportSize({width,height});
        for(const [section,selector,path] of [
          ["Overview",".metric","overview"],["Graphs",".desktop-graph .plotSvg","graphs"],
          ["Positions",".archive-history tbody tr","positions"],["Player Profile",".pp-summary","profile"],
          ["Tournaments",".tournament-index tbody tr","tournaments"],["Rush → Final",".flow-analysis","transition"],
          ["Hands",".tracker-hands tbody tr","hands"],["Replayer",".replay .hr-felt","replay"],
          ["Decision Review",".decision-review","decision-review"],["Settings",".settings","settings"],
        ]) {
          await button("Rush").click();
          await navBtn(section).click();
          await page.locator(selector).first().waitFor();
          assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth),width, section+" RU overflow");
          assert(await page.locator("nav.workspace-nav").evaluate(nav=>nav.scrollWidth<=nav.clientWidth+1), "RU navigation should fit");
          await page.getByLabel(ru("Blind level"),{exact:true}).waitFor();
          if(section==="Decision Review") {
            await button(ru("Scan full archive")).click();
            await page.getByRole("button",{name:/BR9900/}).first().waitFor();
          }
          if(section==="Graphs") {
            await button(ru("Showdown")).click();
            await button(ru("Showdown")).click();
          }
          await page.screenshot({path:`${directory}/${width}x${height}-ru-${path}.png`});
        }
        await button("Final").click();
        await navBtn("Hands").click();
        await page.locator(".tracker-hands tbody tr").filter({hasText:"BR9900"}).getByRole("button",{name:/BR9900/}).last().click();
        await button(ru("Jump to supported decision")).click();
        await button(ru("Analyze Final decision")).click();
        const choice=page.getByLabel(ru("Hero decision"),{exact:true});
        await choice.selectOption("3");
        await page.locator(".decision-felt").waitFor();
        const grid=page.locator(".night-workbench .range-pane .night-matrix");
        assert.equal(await grid.getByRole("button").count(),169);
        const box=await grid.boundingBox();
        assert(box && box.width>300 && box.height<height,"The range matrix must fit the desktop viewport dimensions");
        assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth),width,"Decision Analysis RU overflow");
        await page.screenshot({path:`${directory}/${width}x${height}-ru-decision.png`,fullPage:true});
      }
      assert.deepEqual(errors,[]);
      console.log("RU default, EN/RU persistence, and Russian desktop workflows at 1366×768 / 1920×1080 passed.");
      return;
    }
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
        ["Decision Analysis",".night-workbench","decision"],["Decision Review",".decision-review","decision-review"],["Settings",".settings","settings"],
      ]) {
        await button("Rush").click();
        await nav(label).click();
        await page.locator(selector).first().waitFor();
        assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), width, label + ": document overflow");
        if(label==="Overview") {
          const plot=await page.locator(".overview-chart .plot").boundingBox();
          const pane=await page.locator(".archive-dashboard .stats").boundingBox();
          const below=await page.locator(".tournament-overview").boundingBox();
          assert(plot && plot.height>=185,"Overview graph must have a real plotting area");
          assert(pane && below && pane.y+pane.height<=below.y,"Stats and tournament summary must not overlap");
        }
        if(label==="Positions") {
          const row = await page.locator(".position-grid tbody tr").first().boundingBox();
          assert(row.height >= 29 && row.height <= 38, "Position row height");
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
    await page.getByText("duplicates: 49",{exact:false}).waitFor();
    await page.getByRole("dialog",{name:"MBR Tracker"}).getByRole("button",{name:"Close",exact:true}).click();
    for(const [width,height] of [[1366,768],[1920,1080]]) {
      await page.setViewportSize({width,height});
      await button("Rush").click();
      await nav("Graphs").click();
      await page.locator(".desktop-graph .plotSvg").waitFor();
      assert.equal(await button("Showdown").getAttribute("aria-pressed"),"true");
      assert.equal(await button("Non-showdown").getAttribute("aria-pressed"),"true");
      await button("Showdown").click();
      assert.equal(await button("Showdown").getAttribute("aria-pressed"),"false");
      await button("Showdown").click();
      await page.getByLabel("Graph range").selectOption("-50");
      await nav("Positions").click();
      await button("Stats Explorer").click();
      await button("Stat detail VPIP").click();
      const matrix=page.getByRole("dialog",{name:"Stat Detail"});
      await matrix.getByLabel("Stat matrix").waitFor();
      assert.equal(await matrix.getByLabel("Stat matrix").getByRole("button").count(),169);
      await button("Pin detail").click();
      await page.getByRole("region",{name:"Stat Detail"}).waitFor();
      await page.screenshot({path:directory+"/"+width+"x"+height+"-stat-detail.png",fullPage:true});
      await page.keyboard.press("Escape");
      await page.getByRole("region",{name:"Stat Detail"}).waitFor({state:"detached"});
      await button("Final").click();
      await nav("Hands").click();
      await button("Replay BR9900").click();
      await button("Jump to supported decision").click();
      await button("Analyze Final decision").click();
      await page.getByLabel("Hero decision").selectOption("3");
      await page.getByLabel("Opponent range text").fill("KsKd");
      await page.getByLabel("Rules profile").selectOption("custom");
      const profile='{"room":"Synthetic","payouts":[4,3,2],"outcomes":[[0.5,0.75],[2.5,0.25]]}';
      await page.getByText("Import advanced rules",{exact:true}).click();
      await page.getByLabel("Custom rules JSON").fill(profile);
      await page.getByLabel("I confirm the archive includes every remaining player").check();
      await page.getByLabel("Assume one bounty per KO",{exact:false}).check();
      await button("Show ICM baseline").click();
      await page.getByText("ICM before forced bets",{exact:false}).waitFor();
      await button("Compare fold and call").click();
      await page.getByText("Call − Fold",{exact:true}).waitFor();
      assert.match(await page.locator(".night-results").innerText(),/equity 100\.00%/);
      assert.match(await page.locator(".night-results").innerText(),/Pot odds 45\.00%/);
      await page.screenshot({path:directory+"/"+width+"x"+height+"-modeled-decision.png",fullPage:true});
      await nav("Decision Review").click();
      await page.getByText("Advanced batch preview",{exact:true}).click();
      await button("Scan archive batch").click();
      await page.locator(".decision-review").getByRole("button",{name:"Replay BR9900",exact:true}).waitFor();
      assert.match(await page.locator(".decision-review").innerText(),/0 scored/);
      await page.getByLabel("Review range").fill("9h9d");
      await page.getByLabel("Explicit rules profile JSON for scored batches").fill(profile);
      await page.getByLabel("Confirm complete Final rosters",{exact:false}).check();
      await button("Scan archive batch").click();
      await page.getByText("Scored research records and model parameters").waitFor();
      await page.screenshot({path:directory+"/"+width+"x"+height+"-modeled-review.png"});
      const bulk=page.getByRole("region",{name:"Resumable archive review"});
      await bulk.getByRole("button",{name:"Scan full archive",exact:true}).click();
      await bulk.getByRole("button",{name:"Open BR9900 in replay",exact:true}).waitFor();
      assert.match(await bulk.innerText(),/Global sort/);
      await bulk.getByRole("button",{name:"Find saved reviews",exact:true}).click();
      await bulk.getByRole("button",{name:"Resume saved settings",exact:true}).click();
      await bulk.getByRole("button",{name:"Open BR9900 in replay",exact:true}).waitFor();
      await page.getByLabel("Review range").fill("KsKd");
      assert.equal(await bulk.getByRole("button",{name:"Open BR9900 in replay",exact:true}).count(),0,
                   "past archive scores must not remain under changed assumptions");
      await page.getByLabel("Review range").fill("9h9d");
      await page.locator(".decision-review").getByRole("button",{name:"Replay BR9900",exact:true}).click();
      assert.equal((await page.locator(".hr-street").innerText()).toLowerCase(),"river");
    }
    assert.deepEqual(errors, []);
    console.log("Overnight UI smoke passed at both resolutions: beta regressions, graphs, 169-class detail, Final ICM/range/fold-call, scored and unscored review, exact replay jump");
  } finally { if(browser) await browser.close(); backend.stdin.end(); }
})().catch(error => { console.error(error); process.exitCode = 1; });
