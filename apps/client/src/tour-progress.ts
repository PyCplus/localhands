import type {TourDefinition} from './tour-registry';
export type SavedTour={version:number;stepId:string;chapterId:string;completedStepIds:string[];status:'paused'|'active'|'completed';lastUpdatedAt:string};
export function readTourProgress(raw:string|null,definitions:TourDefinition[],version:number):Record<string,SavedTour>{
 try{
  const parsed=JSON.parse(raw||'{}');if(!parsed||typeof parsed!=='object'||Array.isArray(parsed))return {};
  const result:Record<string,SavedTour>={};
  for(const tour of definitions){const value=parsed[tour.id];if(!value||value.version!==version||!tour.steps.some(s=>s.id===value.stepId)||!['paused','active','completed'].includes(value.status)||!Array.isArray(value.completedStepIds))continue;const ids=new Set(tour.steps.map(s=>s.id));result[tour.id]={version,stepId:value.stepId,chapterId:tour.steps.find(s=>s.id===value.stepId)!.chapter,completedStepIds:value.completedStepIds.filter((id:unknown)=>typeof id==='string'&&ids.has(id)),status:value.status,lastUpdatedAt:typeof value.lastUpdatedAt==='string'?value.lastUpdatedAt:''}}
  return result;
 }catch{return {}}
}
