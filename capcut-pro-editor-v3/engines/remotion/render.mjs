import {readFile} from 'node:fs/promises';
import {fileURLToPath} from 'node:url';
import path from 'node:path';
import {bundle} from '@remotion/bundler';
import {renderMedia, selectComposition} from '@remotion/renderer';

const [propsPath, outputLocation] = process.argv.slice(2);
if (!propsPath || !outputLocation) throw new Error('Usage: node render.mjs props.json output.mov');
const root = path.dirname(fileURLToPath(import.meta.url));
const inputProps = JSON.parse(await readFile(propsPath, 'utf8'));
const serveUrl = await bundle({entryPoint: path.join(root, 'src/index.tsx')});
const browserExecutable = process.env.CFT_CHROME_PATH || null;
const composition = await selectComposition({serveUrl, id: 'CftOverlay', inputProps, browserExecutable});
await renderMedia({composition, serveUrl, inputProps, outputLocation, browserExecutable,
  codec: 'prores', proResProfile: '4444', pixelFormat: 'yuva444p10le', imageFormat: 'png',
  concurrency: 1, overwrite: false});
console.log(`Rendered ${outputLocation}`);
