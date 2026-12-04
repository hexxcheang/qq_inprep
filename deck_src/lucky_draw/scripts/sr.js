// usage: node sr.js scale in.raw w h out.raw
const tf = require('@tensorflow/tfjs');
const fs = require('fs'), path = require('path');
const [scale, inp, w, h, out] = process.argv.slice(2);
const dir = path.join(__dirname, 'node_modules/@upscalerjs/esrgan-thick/models/x' + scale);
const handler = { load: async () => {
  const mj = JSON.parse(fs.readFileSync(path.join(dir, 'model.json')));
  const specs = [], bufs = [];
  for (const g of mj.weightsManifest) { specs.push(...g.weights); for (const p of g.paths) bufs.push(fs.readFileSync(path.join(dir, p))); }
  const all = Buffer.concat(bufs);
  return { modelTopology: mj.modelTopology, weightSpecs: specs, weightData: all.buffer.slice(all.byteOffset, all.byteOffset + all.length), format: mj.format };
}};
(async () => {
  const def = require(path.join(__dirname,'node_modules/@upscalerjs/esrgan-thick/dist/cjs/models/esrgan-thick/src/getModelDefinition.js'));
  const d = (def.default || def.getModelDefinition || def)(+scale);
  d.setup(tf);
  const model = await tf.loadLayersModel(handler);
  const W = +w, H = +h;
  const data = new Float32Array(fs.readFileSync(inp).buffer.slice(0));
  const x = tf.tensor4d(data, [1, H, W, 3]);
  const t0 = Date.now();
  const y = model.predict(x);
  const o = await y.data();
  fs.writeFileSync(out, Buffer.from(o.buffer));
  console.log('done', y.shape, (Date.now() - t0) / 1000 + 's');
})();
