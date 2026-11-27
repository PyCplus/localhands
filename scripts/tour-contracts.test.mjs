import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {tours,tourById,TOUR_VERSION,progressKey} from '../apps/client/src/tour-registry.ts';
import {readTourProgress} from '../apps/client/src/tour-progress.ts';
test('progress is separated between real accounts, sandbox sessions and actors',()=>{
 assert.notEqual(progressKey(true,'one'),progressKey(false,'one'));assert.notEqual(progressKey(true,'one'),progressKey(true,'two'));
});
test('invalid, outdated or unknown saved steps cannot break resumption',()=>{
 for(const raw of ['not json','null','[]','{"core":{"version":0}}',JSON.stringify({core:{version:TOUR_VERSION,stepId:'removed',status:'active',completedStepIds:[]}})])assert.deepEqual(readTourProgress(raw,tours,TOUR_VERSION),{});
});
test('resume preserves a valid step and discards unknown completion ids',()=>{
 const s=tours[0].steps[4];const result=readTourProgress(JSON.stringify({core:{version:TOUR_VERSION,stepId:s.id,chapterId:'old label',status:'paused',completedStepIds:['discover','removed']}}),tours,TOUR_VERSION);
 assert.equal(result.core.stepId,s.id);assert.equal(result.core.chapterId,s.chapter);assert.deepEqual(result.core.completedStepIds,['discover']);
});
test('every major navigation destination is covered and ids are unique per tour',()=>{
 const core=tours[0];for(const page of ['discover','map','priorities','mine','inbox','impact','leaders','planner','settings'])assert.ok(core.steps.some(s=>s.success==='page:'+page),page);
 assert.deepEqual(tours.map(t=>t.title),['Show me around','Find & Give Help','Host & Coordinate','Advanced Community Tools']);assert.equal(new Set(tours.map(t=>t.id)).size,tours.length);for(const tour of tours)assert.equal(new Set(tour.steps.map(s=>s.id)).size,tour.steps.length);
});
test('scenario setup and fake actor flows are confined to sandbox-only steps',()=>{
 for(const t of tours)for(const s of t.steps){if(s.intent?.startsWith('scenario:'))assert.equal(s.practiceOnly,true,t.id+':'+s.id);assert.ok(s.anchor);assert.ok(!/nth-child|setTimeout/.test(s.anchor));}
});
test('each fixed tour anchor has an explicit source declaration',()=>{
 const fs=['Workspace','Sandbox','ResourceMap','MissionControl','Planner','Settings','ServicePassport','EquipmentLibrary','CampaignJourney','SavedOpportunities','HostService','Delivery','EquipmentLibrary','Matching'];const source=fs.map(f=>readFileSync(new URL('../apps/client/src/'+f+'.web.tsx',import.meta.url),'utf8')).join('\n');
 const dynamic=new Set(['nav-discover','nav-map','nav-priorities','nav-mine','nav-inbox','nav-impact','nav-leaders','opportunity-roles','opportunity-supplies','opportunity-mission','my-work-hours','my-work-schedule','opportunity-save','opportunity-host','subnav-ideas','subnav-people']);
 for(const t of tours)for(const s of t.steps)if(!dynamic.has(s.anchor))assert.ok(source.includes('"'+s.anchor+'"')||source.includes("'"+s.anchor+"'"),t.id+': '+s.anchor);
});

test('old tour links resolve to one of the four consolidated tours',()=>{
 for(const [legacy,current] of [['map','volunteer'],['mission','organizer'],['recovery','advanced'],['account','core']]){
  assert.equal(tourById(legacy).id,current);
 }
});
