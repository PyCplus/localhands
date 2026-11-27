import React from 'react';

const photographs:Record<string,string> = {
  Environment:'garden',Education:'learning','Food & essentials':'pantry',
  Neighborhood:'neighborhood',Animals:'animals','Arts & culture':'arts',
};

export default function CategoryArt({category,large=false}:{category:string;large?:boolean}) {
  return <div className={'rg-art lh-cover-photo'+(large?' large':'')} aria-hidden="true">
    <img src={'/assets/community-art/'+(photographs[category]??'community')+'.webp'} alt="" decoding="async" loading={large?'eager':'lazy'}/>
  </div>;
}

