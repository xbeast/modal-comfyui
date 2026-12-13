const assert = require("node:assert/strict");
class Element {
  constructor() { this.children = []; this.value = ""; }
  append(...children) { this.children.push(...children); }
  replaceChildren() { this.children = []; }
  get childElementCount() { return this.children.length; }
  add(option) { this.value ||= option.value; }
}
const elements = {};
global.document = {getElementById: id => elements[id] ||= new Element(), createElement: () => new Element()};
global.Option = class { constructor(_, value) { this.value = value; } };
const rows = ["base","shared","other","offline"].map((name,i) => ({
  id:name,name,folder:"models",source:"test",size:i===3?null:1e9,
}));
let saved = [];
global.fetch = async (_,opts) => {
  if (opts.body) saved = JSON.parse(opts.body).ids;
  return {ok:true,json:async()=>({models:rows,workflows:{A:["base","shared"],B:["shared","other"]},saved,count:saved.length})};
};
require("./migration.js");
const pick = k => elements["pick-"+k];
(async () => {
  elements.migration.open = true;
  await elements.migration.ontoggle();
  assert(pick("save").disabled);
  pick("add").onclick();
  pick("flow").value = "B";
  pick("add").onclick();
  assert.match(pick("total").textContent,/3 of 4.*3.00 GB/);
  await pick("save").onclick();
  assert.deepEqual(saved,["base","shared","other"]);
  pick("none").onclick();
  pick("search").value = "base";
  pick("all").onclick();
  await pick("save").onclick();
  assert.deepEqual(saved,["base"]);
  pick("none").onclick();
  await pick("save").onclick();
  assert.deepEqual(saved,[]);
  console.log("Picker checks passed");
})();
