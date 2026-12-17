const path = require('node:path');
const fs = require('node:fs');
const {bundle} = require('@remotion/bundler');
const {renderMedia, selectComposition} = require('@remotion/renderer');

async function main() {
  const [props, assets, output, browser, mode] = process.argv.slice(2);
  const inputProps = JSON.parse(fs.readFileSync(props, 'utf8'));
  const serveUrl = await bundle({
    entryPoint: path.join(__dirname, 'film.jsx'),
    publicDir: assets,
    outDir: path.join(__dirname, 'bundle'),
  });
  const options = {serveUrl, inputProps, browserExecutable: browser};
  const composition = await selectComposition({...options, id: 'PortraitPV'});
  let last = -1;
  await renderMedia({
    ...options, composition, outputLocation: output, codec: 'h264',
    muted: true, overwrite: false, concurrency: 3, pixelFormat: 'yuv420p',
    scale: mode === 'preview' ? 0.5 : 1, crf: mode === 'preview' ? 21 : 16,
    imageFormat: 'jpeg', jpegQuality: 96, colorSpace: 'bt709',
    onProgress: ({progress}) => {
      const step = Math.floor(progress * 10);
      if (step > last) console.log(mode, (last = step) * 10 + '%');
    },
  });
}
main().catch(e => {console.error(e); process.exitCode = 1;});
