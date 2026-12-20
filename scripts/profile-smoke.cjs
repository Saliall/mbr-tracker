const assert = require("node:assert/strict");
const {spawn}=require("node:child_process");
const readline=require("node:readline");
const {mkdirSync}=require("node:fs");
const {join,resolve}=require("node:path");
const {pathToFileURL}=require("node:url");
const { chromium }=require(process.env.PLAYWRIGHT_MODULE||"playwright");

(async()=>{
  const worker=spawn(process.env.PYTHON||"python",["scripts/ui-smoke-backend.py"],{env:{...process.env,PYTHONPATH:".",MBR_PRO_SMOKE:"1",MBR_TACTICAL_SCREEN:"1"},stdio:["pipe","pipe","inherit"]});
  const replies=new Map();
  const rl=readline.createInterface({input:worker.stdout});
  const ready=new Promise((res,rej)=>{
    rl.once("line",line=>{assert.equal(JSON.parse(line).ready,true);res();});
    worker.once("exit",()=>rej(Error("profile smoke backend exited")));
  });
  const errors=[];
  const snapshots=process.env.MBR_PROFILE_SHOTS;
  if(snapshots)mkdirSync(snapshots,{recursive:true});
  rl.on("line",line=>{const row=JSON.parse(line); if(Array.isArray(row)){replies.get(row[0])?.(row);replies.delete(row[0]);}});
  let browser;
  try {
    await ready;
    browser=await chromium.launch({executablePath:process.env.CHROMIUM||undefined,args:["--no-sandbox","--disable-gpu"]});
    for(const [language,width,height] of [["ru",1366,768],["en",1920,1080],["en",1366,768],["ru",1920,1080]]) {
      const page=await browser.newPage({viewport:{width,height}});
      page.setDefaultTimeout(7500);
      page.on("pageerror",e=>errors.push(String(e)));
      await page.exposeFunction("toBackend",args=>{
        const w=args.slice(); w[0]=language+width+":"+w[0];
        return new Promise(res=>{replies.set(w[0],r=>res([args[0],r[1],r[2]]));worker.stdin.write(JSON.stringify(w)+"\n");});
      });
      await page.addInitScript(lang=>{
        localStorage.setItem("mbr-language",lang);
        globalThis.qt={webChannelTransport:{}};
        const append=HTMLHeadElement.prototype.append;
        HTMLHeadElement.prototype.append=function(...items){
          const script=items.find(n=>n.src==="qrc:///qtwebchannel/qwebchannel.js");
          if(!script)return append.apply(this,items);
          globalThis.QWebChannel=function(_,connected){
            let response;
            connected({objects:{tracker:{result:{connect:fn=>response=fn},send:payload=>{
              Promise.resolve(globalThis.toBackend(JSON.parse(payload))).then(row=>response(JSON.stringify(row)));
            }}}});
          };
          queueMicrotask(()=>script.onload());
        };
      },language);
      await page.goto(pathToFileURL(resolve("dist/index.html")).href+"#desktop");
      const screenshot=async name=>{if(snapshots)await page.screenshot({path:join(snapshots,`${language}-${width}-${name}.png`)});};
      const nav=target=>page.locator(`nav button[data-workspace="${target}"]`).click();
      await nav("Player Profile");
      await page.locator(".pro-profile").waitFor();
      const families=["opening","cold","three","responses","steal","blind","limp","push","cbet","vscbet","delay","checkraise","showdown","results"];
      const popup=page.locator(".tactical-popup");
      const choosePopup=id=>page.locator(`[data-popup-open="${id}"]`).click();
      const closePopup=()=>popup.locator(".popup-head-actions button").last().click();
      for(const stage of ["Rush","Final"]){
        await page.getByRole("button",{name:stage,exact:true}).click();
        await page.locator(".popup-launcher").waitFor();
        for(const family of families) {
          await choosePopup(family);
          await popup.locator("h2").waitFor();
          if(family==="results")await popup.locator(".popup-table").first().waitFor();
          else if(family==="blind")await popup.locator(".popup-content p, .popup-table").first().waitFor();
          else await popup.locator(".popup-table").first().waitFor();
          assert.equal(await popup.getAttribute("data-popup-family"),family);
          assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth),width);
          assert.equal(await popup.getAttribute("role"),"dialog");
          if(snapshots&&((language==="ru"&&width===1366)||(language==="en"&&width===1920))) {
            await page.waitForTimeout(170);
            await screenshot(`${stage.toLowerCase()}-${family}`);
          }
          await closePopup();
        }
      }
      const depth=page.getByLabel(language==="ru"?"Глубина стека":"Profile stack band").first();
      await depth.selectOption("under10");
      const seats=page.getByLabel(language==="ru"?"Игроков в профиле":"Profile seats");
      await seats.selectOption("2");
      const label=language==="ru"?"Опен-пуш":"Open shove";
      const pop=page.locator(`.pro-profile button[aria-label^="${label} ·"]`).first();
      await pop.waitFor();
      assert.match(await pop.getAttribute("aria-label"),/1\/2$/);
      await pop.click();
      assert.equal(await popup.getAttribute("data-popup-family"),"opening");
      assert.match(await popup.locator(".pro-notice").innerText(),/30/);
      const expanded=popup.locator(".popup-head-actions button").nth(1);
      const compactWidth=(await popup.boundingBox()).width;
      await expanded.click();
      assert.equal(await expanded.getAttribute("aria-pressed"),"true");
      assert((await popup.boundingBox()).width>compactWidth);
      await expanded.click();
      const breakdown=popup.locator(".popup-tools select").nth(1);
      await breakdown.selectOption("depth");
      const depthRow=popup.locator(".popup-content tbody tr").filter({hasText:"<10 BB"}).first();
      await depthRow.waitFor();
      await depthRow.locator("button").nth(1).click();
      await popup.locator(".popup-head-actions button").first().click();
      assert.equal(await popup.getAttribute("role"),"region");
      await popup.locator(".popup-inspect button").last().click();
      await page.locator(".popup-matrix .night-matrix").waitFor();
      assert.equal(await popup.locator(".night-matrix button").count(),169);
      await screenshot("matrix");
      await popup.locator(".night-matrix button.observed").filter({hasText:/AA/}).first().click();
      const chosenHand=popup.locator(".popup-history tbody tr").filter({hasText:"BR875"}).locator(".replay-shortcut");
      await chosenHand.waitFor();
      assert.equal(await popup.locator(".popup-history tbody tr").count(),2);
      await screenshot("hands");
      await chosenHand.click();
      await page.locator(".hr-felt").waitFor();
      await page.locator(".replay .panelhead button.link").click();
      await chosenHand.waitFor();
      assert.equal(await depth.inputValue(),"under10");
      assert.equal(await breakdown.inputValue(),"depth");
      assert.equal(await popup.getAttribute("role"),"region");
      assert.equal(await popup.locator(".popup-history .analysis-toolbar button").filter({hasText:"AA"}).count(),1);
      await closePopup();
      await nav("Overview");
      await page.locator(".pro-entry-placements summary").click();
      assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth),width);
      await page.close();
      console.log(`Profile smoke: ${language} ${width}×${height}`);
    }
    assert.deepEqual(errors,[]);
  } finally {if(browser)await browser.close();worker.kill();}
})().catch(err=>{console.error(err);process.exitCode=1;});
