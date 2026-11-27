export function validateGraph(tasks){
 const ids=new Set(tasks.map(t=>t.id));if(ids.size!==tasks.length)throw Error('Task IDs must be unique.');
 const visiting=new Set(),done=new Set();
 function visit(id){if(visiting.has(id))throw Error('Dependencies contain a cycle.');if(done.has(id))return;const t=tasks.find(t=>t.id===id);if(!t)throw Error('A dependency points to a missing task.');if(!Number.isFinite(t.hours)||t.hours<=0)throw Error('Task effort must be greater than zero.');if(!t.skills.length)throw Error('Choose at least one required skill.');visiting.add(id);t.deps.forEach(visit);visiting.delete(id);done.add(id)}
 tasks.forEach(t=>visit(t.id));return true;
}
// Exact branch-and-bound generalized assignment for small community projects.
// Lexicographic objective: maximize covered tasks, then minimize squared utilization.
export function optimize(tasks,volunteers,assignments=[],declines=[]){
 validateGraph(tasks);const byId=new Map(volunteers.map(v=>[v.id,v])),used=Object.fromEntries(volunteers.map(v=>[v.id,0]));
 const locked=assignments.filter(a=>['accepted','invited'].includes(a.status));const seen=new Set();
 for(const a of locked){const t=tasks.find(t=>t.id===a.taskId),v=byId.get(a.volunteerId);if(!t||!v||!v.available||!t.skills.every(s=>v.skills.includes(s))||seen.has(t.id))throw Error('An existing commitment is no longer feasible. Release it before matching.');seen.add(t.id);used[v.id]+=t.hours;if(used[v.id]>v.capacity)throw Error('Existing commitments exceed volunteer capacity.');}
 const candidates=t=>volunteers.filter(v=>v.available&&t.skills.every(s=>v.skills.includes(s))&&!declines.some(d=>d.taskId===t.id&&d.volunteerId===v.id));
 const remaining=tasks.filter(t=>!seen.has(t.id)).map(t=>({...t,candidates:candidates(t)})).sort((a,b)=>a.candidates.length-b.candidates.length||b.hours-a.hours);
 let best=[],bestCount=-1,bestCost=Infinity,nodes=0;const current=[];
 function search(i,count){nodes++;if(count+remaining.length-i<bestCount)return;if(i===remaining.length){const cost=volunteers.reduce((s,v)=>s+(v.capacity?Math.pow(used[v.id]/v.capacity,2):0),0);if(count>bestCount||count===bestCount&&cost<bestCost){bestCount=count;bestCost=cost;best=current.map(a=>({...a}));}return;}
 const t=remaining[i];for(const v of t.candidates.filter(v=>used[v.id]+t.hours<=v.capacity).sort((a,b)=>used[a.id]/a.capacity-used[b.id]/b.capacity)){used[v.id]+=t.hours;current.push({taskId:t.id,volunteerId:v.id,status:'proposed'});search(i+1,count+1);current.pop();used[v.id]-=t.hours;}search(i+1,count);
 }search(0,0);
 const all=[...locked,...best];return {assignments:all,nodes,covered:all.length,total:tasks.length,unmatched:tasks.filter(t=>!all.some(a=>a.taskId===t.id)).map(t=>({taskId:t.id,reason:candidates(t).length?'Qualified volunteers have insufficient remaining capacity.':'No available volunteer meets every required skill, or eligible volunteers declined.'}))};
}
export const initialVolunteers=[
 {id:'v1',name:'Maya Chen',role:'Software engineer',skills:['Programming','Teaching'],capacity:10,available:true,color:'peach'},
 {id:'v2',name:'Jordan Ellis',role:'Community organizer',skills:['Coordination','Outreach'],capacity:8,available:true,color:'sage'},
 {id:'v3',name:'Sam Rivera',role:'Design student',skills:['Design','Outreach'],capacity:6,available:true,color:'lilac'},
 {id:'v4',name:'Aisha Patel',role:'Computer science student',skills:['Programming','Teaching'],capacity:8,available:true,color:'yellow'},
 {id:'v5',name:'Leo Thompson',role:'Library volunteer',skills:['Logistics','Coordination'],capacity:6,available:true,color:'blue'},
 {id:'v6',name:'Olivia Brooks',role:'Educator',skills:['Teaching','Logistics'],capacity:8,available:true,color:'pink'}
];
export function createPlan(goal){
 const garden=/garden|plant|green/i.test(goal),food=/food|meal|pantry/i.test(goal),program=/program|cod|workshop/i.test(goal);
 const titles=garden?['Define the garden plan','Secure a growing space','Create a planting guide','Invite local gardeners','Gather tools and seeds','Prepare the garden beds','Plant together','Share the garden story']:food?['Define the food drive','Confirm a collection space','Plan safe food handling','Spread the word','Gather collection supplies','Sort donated food','Distribute to neighbors','Share the community impact']:program?['Define workshop curriculum','Book a community space','Create learning materials','Spread the word','Prepare laptops & software','Set up the space','Host the workshop','Collect feedback']:['Define success & scope','Confirm a community space','Prepare project resources','Invite the community','Gather tools & supplies','Prepare the space','Run the community event','Collect feedback'];
 const skills=['Coordination','Logistics',program?'Programming':'Teaching','Outreach',program?'Programming':'Logistics','Logistics','Teaching','Coordination'];
 return titles.map((title,i)=>({id:'t'+(i+1),title,hours:[2,2,4,3,3,2,4,1][i],skills:[skills[i]],deps:[[],[],['t1'],['t1','t2'],['t3'],['t2','t5'],['t3','t4','t6'],['t7']][i],stage:[0,0,1,1,2,3,4,5][i],done:false}));
}
