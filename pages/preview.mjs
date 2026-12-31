import http from 'node:http';
import {readFile, realpath} from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';

const base = await realpath(fileURLToPath(new URL('../_site/',import.meta.url)));
const types = {'.html':'text/html; charset=utf-8','.css':'text/css','.js':'text/javascript',
  '.svg':'image/svg+xml','.png':'image/png','.woff2':'font/woff2','.txt':'text/plain; charset=utf-8'};
const prefix='/ai-reports-and-behavior/';
const server=http.createServer(async(req,res)=>{
  try {
    let name=decodeURIComponent(new URL(req.url,'http://127.0.0.1').pathname);
    if(name.startsWith(prefix))name=name.slice(prefix.length);
    if(name.endsWith('/')||!name)name+='index.html';
    const file=await realpath(path.join(base,name));
    if(!file.startsWith(base+path.sep))throw Error();
    const data=await readFile(file);
    res.writeHead(200,{'Content-Type':types[path.extname(file)]||'application/octet-stream','Cache-Control':'no-store','X-Content-Type-Options':'nosniff'});
    res.end(data);
  } catch {
    res.writeHead(404,{'Content-Type':'text/plain'}).end('Page not found');
  }
});
server.listen(4173,'127.0.0.1',()=>console.log('Preview at http://127.0.0.1:4173'+prefix));
