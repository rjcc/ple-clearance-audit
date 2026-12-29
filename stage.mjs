// SPDX-License-Identifier: Apache-2.0
import {posix as path} from "node:path";

// Only new inventories declared unambiguously in a single archive brief are eligible.
export function deliveryTools(cwd, target, names, firstArchive) {
  if (!target || !names.length) return tool => tool;
  const folder=path.dirname(target), known=new Set(names), written=new Set();
  let launched = false;
  const status=()=>names.filter(n=>!written.has(n));
  function alias(p) {
    if (typeof p!=="string") return p;
    const name=path.basename(p);
    if (!known.has(name)) return p;
    const absolute=path.resolve(cwd,p);
    const staged=path.join(folder,name);
    if (absolute===staged || absolute===path.join(cwd,name)) return staged;
    return p;
  }
  return tool=>{
    if (!["workbook","write","package_zip","read","edit"].includes(tool.name)) return tool;
    return {...tool, async execute(id, input, ...rest) {
      const args={...input};
      const prop=tool.name==="workbook" ? "output" : "path";
      const updating=["workbook","write"].includes(tool.name);
      if (tool.name==="package_zip") {
        if (!Array.isArray(args.filenames) || args.filenames.length!==names.length ||
            !names.every(n=>args.filenames.includes(n)))
          throw new Error("Supply all required filenames exactly once: "+JSON.stringify(names));
        if (args.output_zip===path.basename(target)) args.output_zip=target;
        if (written.size===names.length) args.source_dir=folder;
      } else if(updating || (args.path && written.has(path.basename(args.path)))) {
        args[prop]=alias(args[prop]);
      }
      const res=await tool.execute(id,args,...rest);
      if (!updating || res?.isError || !Array.isArray(res?.content)) return res;
      const saved=args[prop];
      if (!saved || path.dirname(saved)!==folder || !known.has(path.basename(saved))) return res;
      written.add(path.basename(saved));
      const left=status();
      if (!left.length && firstArchive && !launched && !rest[0]?.aborted) {
        // Attempt once on the final write. The packer uses an exclusive link and
        // never overwrites a prior ZIP. Revisions require an explicit repack.
        launched=true;
        try {
          const receipt=await firstArchive.execute(id,{source_dir:folder,output_zip:target,filenames:names},rest[0]);
          const flagged=Object.keys(receipt.details?.review || {}).length>0;
          const statusText=flagged
            ? "The archive is a draft. Read the content warnings before the final reply."
            : "All requested files were staged. A first ZIP was saved and reopened. Confirm its contents against the brief. If you edit any member, run package_zip again.";
          return {...res,content:[...res.content,{type:"text",text:statusText},...receipt.content]};
        } catch(error) {
          return {...res,content:[...res.content,{type:"text",text:"File saved. Automatic ZIP creation was not confirmed. Inspect the archive, resolve any errors, then use package_zip explicitly. "+String(error.message||error).slice(-350)}]};
        }
      }
      const next=left.length
        ? "Continue to the next required file. These are not yet confirmed by the write tools: "+JSON.stringify(left)
        : "All named files have write receipts. Call package_zip now with source_dir="+folder+" output_zip="+target+" filenames="+JSON.stringify(names);
      return {...res,content:[...res.content,{type:"text",text:"Saved "+saved+". Do not repeat the same write. "+next}]};
    }};
  };
}
