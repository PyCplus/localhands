import React from 'react';
import {ArrowRight,FlaskConical,Play} from 'lucide-react';
export type {TourPage as TutorialDestination} from './tour-registry';
export {TourExperience as InteractiveTutorial} from './Tours.web';
export function DemoOptions({demoUrl,practice,onSandbox,onStory}:{demoUrl:string;practice:boolean;onSandbox:()=>void;onStory:()=>void;onTutorial:()=>void}){
 return <div className="lh-demo-options"><p>Explore LocalHands in fictional scenarios. No account needed.</p><article><Play size={19}/><div><h3>Guided Demo</h3><p>Follow a community need through helping, coordination, and a reviewed result.</p><button className="rg-button rg-primary" onClick={onStory}>Try Guided Demo <ArrowRight size={14}/></button></div></article><article><FlaskConical size={19}/><div><h3>Sandbox</h3><p>Explore freely with fictional neighbors, projects and contributions.</p>{practice?<button className="rg-button" onClick={onSandbox}>Explore Sandbox</button>:<a className="rg-button" href={demoUrl+'?sandbox=1'}>Explore Sandbox</a>}</div></article><article><h3>Real Account</h3><p>Find and organize real opportunities.</p><a className="rg-button" href="/?account=create">Create Free Account</a></article></div>;
}
