// Execute only against an isolated copy through lceda-pro invoke --code-file.
let ready = false
for(let i=0; i<15 && !ready; ++i) {
  ready = await eda.dmt_Project.waitForReady()
  if (!ready) await new Promise(resolve=>setTimeout(resolve,600))
}
if (!ready) throw Error("Project timeout")
const pages = await eda.dmt_Schematic.getAllSchematicPagesInfo()
const boards = await eda.dmt_Pcb.getAllPcbsInfo()
if (pages.length !== 1 || boards.length !== 1) throw Error("Expected one page and one PCB per project")
const out = {version:await eda.sys_Environment.getEditorCurrentVersion()}
const args=__CLI__.args || {}
// Base64 keeps the two-board review below the CLI's 8 MiB per-call limit.
async function bytes(f) {
  const data=new Uint8Array(await f.arrayBuffer()), chunks=[]
  for(let i=0;i<data.length;i+=24576)
    chunks.push(btoa(String.fromCharCode(...data.subarray(i,i+24576))))
  return chunks.join("")
}
async function activate(tab) {
  if (!tab) throw Error("Open failed")
  await eda.dmt_EditorControl.activateDocument(tab)
  if (!await eda.dmt_EditorControl.waitForDocumentReady(tab)) throw Error("Document timeout")
}
// Include the stalled export in the error instead of timing out the entire CLI call.
async function timed(label, action, seconds) {
  let timer
  try {
    const timeout = new Promise((_,reject)=>{
      timer = setTimeout(()=>reject(Error(label + " timeout after " + seconds + "s")),seconds*1000)
    })
    return await Promise.race([action(),timeout])
  } finally {
    clearTimeout(timer)
  }
}
for (const [key, doc] of [["schematic",pages[0]],["pcb",boards[0]]]) {
  const tab = await eda.dmt_EditorControl.openDocument(doc.uuid)
  await activate(tab)
  const pcb = key === "pcb"
  if (pcb) {
    out.stack=await eda.pcb_Layer.getStackup()
    out.poured=(await eda.pcb_PrimitivePour.rebuildAllCopperRegions()).length
    out.models=Object.fromEntries((await eda.pcb_PrimitiveComponent.getAll()).map(c=>
      [c.getState_Designator(),c.getState_Model3D()?.uuid || ""]))
  }
  const text = await (pcb ? eda.pcb_Net : eda.sch_Netlist).getNetlist("JLCEDA")
  const parts = {}
  for (const c of Object.values(JSON.parse(text).components)) {
    const ref = c.props.Designator
    if (!ref || ref in parts) throw Error("Invalid ref " + ref)
    parts[ref] = {value:c.props.Value, footprint:c.props.FootprintName,
      pins:Object.fromEntries(Object.entries(c.pinInfoMap).map(([n,p])=>[n,p.net]))}
  }
  if (!Object.keys(parts).length) throw Error("Empty netlist")
  const drc = pcb ? await eda.pcb_Drc.checkDetailed() : await eda.sch_Drc.check(true,false,true)
  if (pcb && drc.failedItems) throw Error("Incomplete DRC")
  out[key] = {parts, drc}
  if (!pcb) continue
  out.ratlines=(await eda.pcb_Document.getRatlines()).total
  if (drc.state!=="passed" || out.ratlines) continue
  if (args.save && !await eda.pcb_Document.save()) throw Error("Save failed")
  if (args.preview) {
    const fab = await timed("Gerber",()=>eda.pcb_ManufactureData.getGerberFile("REVIEW_ONLY"),70)
    const pos = await timed("Pick and place",()=>eda.pcb_ManufactureData.getPickAndPlaceFile("placements","csv","mm"),40)
    if(!fab?.size || !pos?.size) throw Error("No manufacturing data")
    out.preview = [await bytes(fab),await bytes(pos)]
    // Read the actual assembly, not just names stored in the source.
    const step=await timed("STEP",()=>eda.pcb_ManufactureData.get3DFile("VERIFY","step",["Component Model"],"Parts",false),160)
    if (!step?.size) throw Error("No STEP assembly")
    const text=await step.text()
    out.step=(text.match(/PRODUCT\('[^']+/g)||[]).map(row=>row.slice(9).split("~"))
      .filter(fields=>fields.length>3).map(fields=>fields[0])
    const view=await timed("3D preview",()=>eda.dmt_EditorControl.openPcb3DPreview(tab),35)
    await timed("3D ready",()=>activate(view),35)
    // The document ready signal precedes asynchronous model loading.
    await new Promise(resolve=>setTimeout(resolve,5500))
    const pic=await timed("3D screenshot",()=>eda.dmt_EditorControl.getCurrentRenderedAreaImage(view),20)
    if (!pic?.size) throw Error("No 3D screenshot")
    out.pic=await bytes(pic)
  }
}
return out
