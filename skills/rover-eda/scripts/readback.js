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
const out = {}
for (const [key, doc] of [["schematic",pages[0]],["pcb",boards[0]]]) {
  const tab = await eda.dmt_EditorControl.openDocument(doc.uuid)
  if (!tab || !await eda.dmt_EditorControl.waitForDocumentReady(tab)) throw Error(doc.uuid)
  const pcb = key === "pcb"
  if (pcb && __CLI__.args?.pours) out.poured = (await eda.pcb_PrimitivePour.rebuildAllCopperRegions()).length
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
  if (pcb && __CLI__.args?.preview && drc.state==="passed" && !out.schematic.drc.length) {
    const fab = await eda.pcb_ManufactureData.getGerberFile("REVIEW_ONLY")
    const pos = await eda.pcb_ManufactureData.getPickAndPlaceFile("placements","csv","mm")
    if(!fab?.size || !pos?.size) throw Error("No manufacturing data")
    out.preview = [Array.from(new Uint8Array(await fab.arrayBuffer())),
                   Array.from(new Uint8Array(await pos.arrayBuffer()))]
  }
}
return out
