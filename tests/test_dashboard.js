const {test} = require("node:test");
const assert = require("node:assert/strict");
const {percent, eventCsv} = require("../visiontrack/web/dashboard.js");

test("percent labels preserve undefined and negative scores", () => {
  assert.equal(percent(null), "—");
  assert.equal(percent(0), "0.0%");
  assert.equal(percent(-0.25), "-25.0%");
  assert.equal(percent(0.416667), "41.7%");
});
test("CSV exports exact event data and neutralizes formula labels", () => {
  assert.equal(eventCsv([]), "frame,track_id,label,direction\r\n");
  assert.equal(eventCsv([{frame:3,track_id:2,label:"red",direction:"left_to_right"}]),
    'frame,track_id,label,direction\r\n"3","2","red","left_to_right"\r\n');
  assert.ok(eventCsv([{frame:1,track_id:2,label:'=1+"a"',direction:"right_to_left"}]).includes(`"'=1+""a"""`));
});
