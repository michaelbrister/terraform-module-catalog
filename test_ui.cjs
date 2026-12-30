// Run the embedded UI code with small DOM fixtures for the provider controls.
const fs = require('node:fs');
const vm = require('node:vm');
const assert = require('node:assert/strict');
class Element {
  children = []; value = ''; style = {setProperty() {}};
  append(child) { this.children.push(child); }
  setAttribute(key, value) { this[key] = value; }
  replaceChildren() { this.children = []; }
}
const elements = Object.fromEntries(
  ['inventory','results','state','total','category','query','stats','clouds','section','reports','reset','order']
    .map(k => [k, new Element()])
);
const rows = ['aws', 'azurerm'].map(provider => ({
  provider, id: provider+'/network', name: 'network', title: 'Network', category: 'Networking',
  checks: {Terratest: true}, changes: {}, deps: {}, release_deps: {}, used_by: [], blocked_by: [],
  version: 'v0.1.0', repo: 'https://github.com/michaelbrister/terraform-'+provider+'-network',
  ci: 'success', status: 'Released'
}));
elements.inventory.textContent = JSON.stringify(rows);
let navigate;
const location = {hash: '#all'};
const html = fs.readFileSync('template.html','utf8');
const code = html.split('<script>')[1].split('</script>')[0]
  .replace('{{clouds}}', JSON.stringify({azurerm:'Azure',aws:'AWS',google:'GCP'}));
vm.runInNewContext(code, {
  document: {getElementById: k=>elements[k], createElement: ()=>new Element()},
  location, window: {addEventListener(event, fn) {navigate=fn;}}
});
assert.equal(elements.results.children.length, 2);
assert.equal(elements.clouds.children.length, 4);
location.hash='#aws'; navigate();
assert.equal(elements.results.children.length, 1);
assert.match(elements.results.children[0].children[1].children[1].textContent,/terraform-aws-network/);
assert.equal(elements.reports.children[0].href, 'aws/modules.json');
location.hash='#google'; navigate();
assert.equal(elements.results.children[0].className, 'empty');
location.hash='#all'; navigate();
elements.query.value='azure'; elements.query.oninput();
assert.equal(elements.results.children.length, 1);
assert.equal(elements.results.children[0].children[0].children[1].textContent, 'Azure');
console.log('Provider navigation, empty states, links and search passed');
