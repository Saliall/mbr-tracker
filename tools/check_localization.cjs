const assert=require("node:assert/strict");const fs=require("node:fs");
const ts=require("typescript");const dict=require("../src/catalogue.json");
assert(Object.keys(dict).length>100);
for(const [k,v] of Object.entries(dict)) assert(k.trim()&&typeof v==="string"&&v.trim(),"Empty localization key/value: "+k);
for(const file of fs.readdirSync("src").filter(x=>/\.tsx?$/.test(x))){
 const source=ts.createSourceFile(file,fs.readFileSync("src/"+file,"utf8"),ts.ScriptTarget.Latest,true,file.endsWith(".tsx")?ts.ScriptKind.TSX:ts.ScriptKind.TS);
 function verify(n) {
  if(ts.isCallExpression(n)&&ts.isIdentifier(n.expression)&&n.expression.text==="t"&&n.arguments.length===1&&ts.isStringLiteral(n.arguments[0])) {
    const key=n.arguments[0].text;
    assert(Object.hasOwn(dict,key),file+": missing localized label "+key);
  }
  ts.forEachChild(n,verify);
 }
 verify(source);
}
console.log("Localized message catalogue and literal keys verified.");
