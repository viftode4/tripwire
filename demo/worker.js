importScripts('https://cdn.jsdelivr.net/pyodide/v0.27.7/full/pyodide.js');

const engine = (async () => {
  const py = await loadPyodide();
  const response = await fetch('./workflow.zip');
  if (!response.ok) throw new Error('Tripwire source bundle could not load');
  py.unpackArchive(await response.arrayBuffer(), 'zip');
  await py.runPythonAsync('import json\nfrom receipt_workflow import parse_run');
  return py;
})();

self.onmessage = async ({ data }) => {
  try {
    const py = await engine;
    py.globals.set('request_json', JSON.stringify(data));
    const result = py.runPython('json.dumps(parse_run(json.loads(request_json)))');
    self.postMessage(JSON.parse(result));
  } catch (error) {
    self.postMessage({error: error.message});
  }
};
