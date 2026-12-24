// The extension of project files (treegen/project.py has the same pair).
export const PROJECT_EXT = ".askrgarden";
/** what older versions wrote: the same document */
export const OLD_PROJECT_EXT = ".treegen.json";
/** for file pickers: the first one is what a new file gets */
export const PROJECT_EXTS = `${PROJECT_EXT},${OLD_PROJECT_EXT}`;
/** a file name without its project extension */
export const projectStem = (name: string) => name.replace(/(\.askrgarden|\.treegen\.json)$/i, "");
