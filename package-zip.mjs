// SPDX-License-Identifier: Apache-2.0
// Only sends the packer and explicit paths to the isolated task. No host paths.
function quote(text) {
  if (typeof text !== "string" || !text.trim() || text.length > 16384 || text.includes("\0"))
    throw new Error("Expected a nonempty path");
  return "'" + text.replaceAll("'", "'\\''") + "'";
}

export function zipTool(run, source, cwd) {
  return {
    name: "package_zip", label: "Package and verify ZIP",
    description: "Create a ZIP from existing files in one directory and verify all bytes by reopening it. Supply the directory, full output ZIP path, and exact filenames without paths. Do not include extra files.",
    parameters: {
      type:"object", required:["source_dir","output_zip","filenames"],
      properties:{
        source_dir:{type:"string"}, output_zip:{type:"string"},
        filenames:{type:"array",items:{type:"string"},minItems:1,maxItems:200}
      }, additionalProperties:false
    },
    async execute(_id, {source_dir,output_zip,filenames}, signal) {
      if (signal?.aborted) throw new Error("aborted");
      if (!Array.isArray(filenames) || !filenames.length || filenames.length > 200 ||
          filenames.some(n=>typeof n !== "string" || n.length > 255 || /[\\/]/.test(n))) {
        throw new Error("Supply 1 to 200 root filenames, without directory names.");
      }
      const args = [source_dir, output_zip, ...filenames].map(quote).join(" ");
      const command = "cd "+quote(cwd)+" || exit 1\npython3 -I -c "+quote(source)+" -- "+args;
      const result = await run(command);
      if (result.timed_out || result.truncated || result.exit_code !== 0) {
        throw new Error("ZIP not verified. " + (result.output||"").slice(-600));
      }
      const sizes = JSON.parse(result.output);
      if (Object.keys(sizes).length !== filenames.length ||
          !filenames.every(n=>Number.isSafeInteger(sizes[n]) && sizes[n]>0))
        throw new Error("ZIP readback inventory does not match.");
      return {content:[{type:"text",text:"Verified ZIP at "+output_zip+" by reading back every file. Member bytes: "+JSON.stringify(sizes)}],details:{sizes}};
    }
  };
}
