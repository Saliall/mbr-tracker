const assert = require("node:assert/strict");
const {spawn}=require("node:child_process");
const readline=require("node:readline");
const {mkdirSync}=require("node:fs");
const {join,resolve}=require("node:path");
const {pathToFileURL}=require("node:url");
const { chromium }=require(process.env.PLAYWRIGHT_MODULE||"playwright");

(async()=>{
  const worker=spawn(process.env.PYTHON||"python",["scripts/ui-smoke-backend.py"],{env:{...process.env,PYTHONPATH:".",MBR_PRO_SMOKE:"1"},stdio:["pipe","pipe","inherit"]});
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
      await screenshot("01-rush-profile");
      const stage=page.getByRole("button",{name:"Final",exact:true});
      await stage.click();
      const depth=page.getByLabel(language==="ru"?"Глубина стека":"Profile stack band");
      await depth.selectOption("under10");
      const seats=page.getByLabel(language==="ru"?"Игроков в профиле":"Profile seats");
      if(await seats.count())await seats.selectOption("2");
      const label=language==="ru"?"Опен-пуш":"Open shove";
      const pop=page.locator(`.pro-profile button[aria-label^="${label} ·"]`).first();
      await pop.waitFor();
      const info=await pop.getAttribute("aria-label");
      assert.match(info,/1\/2$/);
      await screenshot("02-final-profile");
      await pop.click();
      await page.locator(".pro-popup").waitFor();
      assert.match(await page.locator(".pro-notice").innerText(),/30/);
      await screenshot("03-stat-popup");
      await page.locator(".pro-popup button").last().click();
      await page.locator(".night-detail .night-matrix").waitFor();
      await screenshot("06-starting-hand-matrix");
      await page.locator(".night-detail .panelhead button").last().click();
      await pop.click();
      await page.locator(".pro-popup button.primary").click();
      await page.locator("#profile-hands tbody tr").filter({hasText:"BR875"}).locator(".replay-shortcut").waitFor();
      assert.equal(await page.locator("#profile-hands tbody tr").count(),2);
      await screenshot("04-opportunities");
      await page.locator("#profile-hands tbody tr").filter({hasText:"BR875"}).locator(".replay-shortcut").click();
      await page.locator(".hr-felt").waitFor();
      await page.locator(".replay .panelhead button.link").click();
      await page.locator("#profile-hands tbody tr").filter({hasText:"BR875"}).locator(".replay-shortcut").waitFor();
      assert.equal(await depth.inputValue(),"under10");
      await nav("Overview");
      await page.locator(".pro-entry-placements summary").click();
      await screenshot("05-final-entry-places");
      assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth),width);
      await page.close();
      console.log(`Profile smoke: ${language} ${width}×${height}`);
    }
    assert.deepEqual(errors,[]);
  } finally {if(browser)await browser.close();worker.kill();}
})().catch(err=>{console.error(err);process.exitCode=1;});
