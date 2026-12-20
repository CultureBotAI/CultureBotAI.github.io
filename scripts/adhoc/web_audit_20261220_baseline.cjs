// X-Mech website audit, 2026-12-20. Read only the original audit URLs and
// rubric from the PR base. Replaying the checks must use the same sample.
const {execFileSync} = require('node:child_process');
const base = '039e1672dd4d60f015b0307c4f216e39a7289522';
module.exports = file => JSON.parse(execFileSync('git',['show',base+':'+file],{cwd:__dirname,encoding:'utf8',maxBuffer:4*1024*1024}));
