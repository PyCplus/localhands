import type {Microtask, Role, Supply, SupplyProgress} from './community-api';

export type MapKind='giving'|'volunteer';
export type Need='high'|'moderate'|'low'|'unknown';
export type Bounds=[number,number,number,number];
export type Coordinates=[number,number];
export type MapItem=Supply & SupplyProgress;
export type MapRole=Role & {accepted:number;pending:number;attended:number;available:number;unfilled:number};
export type MapOpportunity={
 project_id:string;revision:number;project_title:string;organization:string;organization_kind:string;
 city:string;region:string;country?:string;public_venue?:string;confirmed_at:string;expires_at:string;logistics:string;
 starts_at:string|null;timezone:string;demo:boolean;distance_km:number|null;need:Need;score:number|null;title:string;microtask?:Microtask;
 campaign?:{id:string;title:string}|null;
} & ({kind:'giving';items:MapItem[];item_count:number;item_categories:string[];accepting_pledges:boolean;need_policy:string;
 kit_progress?:{title:string;target:number;assembled:number;bottlenecks:string[]}|null;verified_items:{title:string;unit:string;received:number}[]}
 |{kind:'volunteer';role:MapRole});
export type MapFeature={type:'Feature';id:string;geometry:{type:'Point';coordinates:Coordinates};properties:MapOpportunity};
export type MapResponse={type:'FeatureCollection';features:MapFeature[];result_count:number;as_of:string;truncated:boolean;available:boolean};
export type Organization={name:string;kind:string;website:string;verified_at:string|null};
export type Publication={latitude:number;longitude:number;priority:string;logistics:string;confirmed_at:string;expires_at:string};
export type HostMapStatus={organization:Organization|null;publication:Publication|null};
export const needLabels:Record<Need,string>={high:'High need',moderate:'Moderate need',low:'Low need',unknown:'Needs reconfirmation'};
export const kindLabels:Record<MapKind,string>={giving:'Giving',volunteer:'Volunteering'};
export function mapSite(properties:MapOpportunity){return `${properties.organization}${properties.city?' · '+properties.city:''}`;}
export function boundsAround(center:Coordinates,radius:number):Bounds{
 const [lng,lat]=center, dy=radius/110, dx=radius/(110*Math.max(.18,Math.cos(lat*Math.PI/180)));
 return [Math.max(-180,lng-dx),Math.max(-85,lat-dy),Math.min(180,lng+dx),Math.min(85,lat+dy)];
}
