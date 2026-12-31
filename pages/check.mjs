// Validate static links with case-sensitive paths, even on Windows.
import {readdirSync, readFileSync} from 'node:fs';
import path, {posix} from 'node:path';
import {fileURLToPath} from 'node:url';
import assert from 'node:assert/strict';

process.chdir(fileURLToPath(new URL('../_site/',import.meta.url)));
const files = new Set(readdirSync('.', {recursive:true,withFileTypes:true})
    .filter(d=>d.isFile()).map(d=>path.join(d.parentPath,d.name).split(path.sep).join('/')));
const html = new Map([...files].filter(f=>f.endsWith('.html')).map(f=>[f,readFileSync(f,'utf8')]));
let links=0, embeds=0;
for(const [file,txt] of html){
  const generated=!file.startsWith('play/');
  if (generated) {
    assert.equal(txt.match(/<h1\b/g)?.length,1,file);
    assert(!/\b(?:[a-z]:[\\/]+users[\\/]|file:\/\/|localhost:|127\.0\.0\.1:)/i.test(txt),file);
  }
  if(file.startsWith('studies/')){
    for (const id of ['design','results','discussion','limits','verification']){
      assert(txt.includes('id="'+id+'"'),file+' missing '+id);
    }
    if(txt.includes('<iframe '))embeds++;
  }
  for(const [,href] of txt.matchAll(/\b(?:href|src)="([^"]+)"/g)){
    if(/^(https?:|mailto:|data:)/.test(href))continue;
    const [raw,hash] = href.split('#');
    const target=raw?posix.join(posix.dirname(file),decodeURIComponent(raw)):file;
    assert(!raw.startsWith('/') && files.has(target),file+' missing '+href);
    if(hash && html.has(target)){
      const page=html.get(target);
      assert(page.includes('id="'+hash+'"')||page.includes('data-study="'+hash+'"'),file+' missing '+href);
    }
    links++;
  }
}
for(const [,href] of readFileSync('assets/site.css','utf8').matchAll(/url\(([^)]+)\)/g)){
  assert(files.has('assets/'+href),'Missing asset '+href);
}
assert.equal([...files].filter(f=>f.startsWith('studies/')&&f.endsWith('.html')).length,13);
assert.equal(html.get('index.html').match(/<tr data-group=/g)?.length,13);
assert.equal(embeds,7);
console.log('Verified '+links+' internal links and assets, including '+embeds+' embedded reports.');
