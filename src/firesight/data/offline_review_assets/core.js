/* Offline review interchange. No network, labels, or reviewer decisions embedded. */
(function(root) {
  'use strict';
  const fields=['reviewer_id','label','confidence','full_context_verified','blind_independent_review','rationale','reviewed_utc'];
  const labels=['smoke_present','no_visible_smoke','uncertain'];
  function blank(){return Object.fromEntries(fields.map(k=>[k,'']));}
  function checkReview(value, reviewer){
    if(!value || typeof value!=='object' || Array.isArray(value) || Object.keys(value).some(k=>!fields.includes(k))) throw Error('Invalid review fields');
    let v={...blank(),...value};
    if(fields.some(k=>typeof v[k]!=='string')) throw Error('Review values must be text');
    if(v.reviewer_id && v.reviewer_id!==reviewer) throw Error('Wrong reviewer');
    if(v.label && !labels.includes(v.label)) throw Error('Unknown label');
    if(v.confidence && !['high','medium','low'].includes(v.confidence)) throw Error('Unknown confidence');
    for(const k of ['full_context_verified','blind_independent_review']) if(!['','true','false'].includes(v[k])) throw Error('Invalid confirmation');
    if(v.reviewed_utc && !/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{3})?Z$/.test(v.reviewed_utc)) throw Error('Invalid review timestamp');
    return v;
  }
  function complete(v){return !!(v && labels.includes(v.label) && ['high','medium','low'].includes(v.confidence) && v.rationale.trim() && v.reviewer_id && v.reviewed_utc && !(v.confidence==='low' && v.label!=='uncertain'));}
  function validateBackup(b,p){
    if(!b || b.schema!=='firesight-offline-review-v1' || b.package_id!==p.package_id || b.reviewer_id!==p.reviewer_id || !b.reviews || Array.isArray(b.reviews) || typeof b.reviews!=='object') throw Error('Backup belongs to a different package or reviewer');
    const known=new Map(p.items.map(x=>[x.row.image_key,x])); const out={};
    for(const [key,x] of Object.entries(b.reviews)){
      if(!known.has(key) || !x || x.member_sha256!==known.get(key).row.member_sha256) throw Error('Unknown image or changed checksum');
      if(Object.keys(x).some(k=>!['member_sha256','review'].includes(k))) throw Error('Invalid backup entry');
      out[key]=checkReview(x.review,p.reviewer_id);
    }
    return out;
  }
  function backup(p,reviews){
    const b={schema:'firesight-offline-review-v1',package_id:p.package_id,reviewer_id:p.reviewer_id,saved_utc:new Date().toISOString(),reviews:{}};
    for(const item of p.items){const k=item.row.image_key;if(reviews[k]) b.reviews[k]={member_sha256:item.row.member_sha256,review:checkReview(reviews[k],p.reviewer_id)};}
    return b;
  }
  function csvCell(v){return '"'+String(v??'').replace(/"/g,'""')+'"';}
  function exportCSV(p,kind,reviews){
    const headers=p.headers[kind]; const lines=[headers.map(csvCell).join(',')];
    for(const item of p.items.filter(x=>x.kind===kind)){
      const review=reviews[item.row.image_key] ? checkReview(reviews[item.row.image_key],p.reviewer_id) : blank();
      lines.push(headers.map(k=>csvCell(fields.includes(k)?review[k]:item.row[k])).join(','));
    }
    return lines.join('\r\n')+'\r\n';
  }
  const api={fields,labels,blank,checkReview,complete,validateBackup,backup,exportCSV};
  root.FireSightCore=api; if(typeof module!=='undefined' && module.exports) module.exports=api;
})(typeof globalThis!=='undefined'?globalThis:this);
