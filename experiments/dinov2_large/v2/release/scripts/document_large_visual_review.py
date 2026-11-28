"""Preserve AI diagnostic inspection notes; does not modify authoritative labels."""
from pathlib import Path
import json,argparse
import pandas as pd
from PIL import Image,ImageOps,ImageDraw
from firesight.data.model_dataset import image_tensor

root=Path('experiments/dinov2_large/diagnostics_v1');fig=Path('reports/experiments/figures/dinov2_large_diagnostics');parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--review-root',type=Path,default=Path.home()/'Downloads/FireSight_Reviewer_A');review=parser.parse_args().review_root
selection=pd.read_parquet(root/'visual_review_selection.parquet')
notes={
'D01':'Daylight clear scene. Human-positive earliest selected plume is very subtle near far right horizon; all models miss. No quantitative smoke area established.',
'D02':'Later brighter plume/cloud complex enters from far right edge; all models still below 0.5. Truncation at image boundary is a plausible visibility difficulty.',
'D03':'Right-edge plume/cloud structure visible; baseline positive, LoRA/temporal/fusion negative. Visibility alone does not explain regression.',
'D04':'Similar right-edge structure. Scores near threshold; all four positive at 0.5. Camera/event and appearance are coupled.',
'D05':'Human absence control at source reference time; no obvious plume at sheet scale. This does not certify the interval fire-free.',
'D06':'Native-resolution inspection: tiny isolated pale plume in distant saddle near image center, against bright hazy terrain. It shrinks to only a few pixels after letterboxing; all four miss.',
'D07':'Native-resolution inspection: plume is larger than D06, pale and low contrast against bright distant background. All four still miss; not only an earliest-onset problem.',
'D08':'Distant pale plume above ridge; low scores in all models. Exact smoke boundaries not annotated.',
'D09':'Adjacent human absence control: distant haze and bright horizon remain. Retain human label, no new smoke or onset adjudication.',
'D10':'Daylight with bright clouds at right and distant diffuse smoke near right skyline/antenna. Early positive low probabilities all four.',
'D11':'Later broad vertical plume at right behind antenna, visually much more conspicuous. All models positive; baseline score strongest.',
'D12':'Distant plume with clouds and tower nearby. Baseline detects; LoRA and downstream stages miss. Background cloud confusion plausible, not proven.',
'D13':'Similar skyline plume/clouds; temporal barely exceeds 0.5 while fusion falls below it. A modest score shift flips a correct decision.',
'D14':'Plume/cloud structure persists; LoRA slightly below, temporal slightly above and fusion slightly below 0.5. Threshold sensitivity, not new evidence of onset.',
'D15':'Adjacent human absence control with clouds, haze and tower. Scores around 0.31–0.41 despite absence; lower thresholds would create false positives.',
'D16':'Daylight, scattered bright clouds, early weak distant plume near left-center ridge; all miss. Banner is present in raw image but masked in model input.',
'D17':'Later tall distinct plume near left-center ridge, with other clouds farther right; all detect, but adapted stages are less confident.',
'D18':'Native-resolution inspection: small dark rising plume above left-center ridge. Baseline 0.698 versus LoRA 0.315; downsampling and confidence shift both plausible.',
'D19':'Large distinct distant vertical plume; baseline and temporal detect while LoRA and fusion are just below 0.5. Not all regressions are tiny plumes.',
'D20':'Substantial vertical plume; baseline high, other stages near 0.5. All four exceed 0.5; adapted scores remain close to the decision boundary.',
'D21':'Human absence control before first human positive; bright sky and clouds, no conspicuous vertical plume. No interval-level certification.',
'D22':'Diagnostic false positive only at threshold 0.3: human absence, bright right-hand cloud bank and distant haze; original v1 threshold 0.5 remains correct.',
'D23':'Diagnostic false positive only at threshold 0.2 for LoRA/time/fusion: HPWREN Los Pinos daytime blue sky, thin clouds and distant haze. Original v1 threshold 0.5 is correct.',
'D24':'Monochrome HPWREN High Point absence control, daylight terrain with horizon haze, low scores all four. Not an independent fire-free certification.'}
assert set(notes)==set(selection.review_id)
records=[]
for r in selection.itertuples():records.append({'review_id':r.review_id,'image_key':r.image_key,'member_sha256':r.member_sha256,'original_human_label':int(r.label),'reviewer':'AI_diagnostic','independent_human_review':False,'changes_labels':False,'notes':notes[r.review_id]})
(root/'visual_inspection_notes.json').write_text(json.dumps({'scope':'24 deterministic diagnostic examples, 3 also inspected at native resolution; qualitative, not segmented or relabeled','image_credit':'HPWREN, University of California San Diego; Regents of the University of California; CC BY-NC 4.0. Contact sheets and crops are FireSight diagnostic derivatives.','records':records},indent=2)+'\n')
policy=json.loads(Path('experiments/dinov2_large/v1/data/v4_two_split/feature_schema.json').read_text())['preprocessing']
# Approximate manual viewing windows, not smoke segmentations or new annotations.
rois={'D06':(.47,.47,.53,.54),'D07':(.46,.46,.54,.55),'D18':(.33,.43,.40,.51),'D19':(.31,.34,.42,.52)}
canvas=Image.new('RGB',(1020,4*300),'white');draw=ImageDraw.Draw(canvas);metadata=[]
for k,(rid,roi) in enumerate(rois.items()):
 r=selection[selection.review_id.eq(rid)].iloc[0];path=review/r.local_review_path
 with Image.open(path) as im:
  im=im.convert('RGB');box=tuple(int(v*d) for v,d in zip(roi,[im.width,im.height,im.width,im.height]));crop=im.crop(box);thumb=ImageOps.contain(crop,(300,250));canvas.paste(thumb,(20,k*300+30));draw.text((20,k*300+5),rid+' approximate native viewing crop',fill='black')
  import numpy as np
  a=image_tensor(path,policy);a=np.clip((a.transpose(1,2,0)*np.array(policy['normalization_std'])+np.array(policy['normalization_mean']))*255,0,255).astype('uint8');model=Image.fromarray(a)
  canvas.paste(model,(370,k*300+30));draw.text((370,k*300+5),'Actual 224x224 model input',fill='black');zoom=ImageOps.contain(model,(280,280),method=Image.Resampling.NEAREST);canvas.paste(zoom,(680,k*300+18));draw.text((680,k*300+2),'Nearest-neighbor enlargement',fill='black');metadata.append({'review_id':rid,'manual_viewing_crop_xyxy':box,'not_smoke_segmentation':True,'native_size':list(im.size),'model_size':[224,224]})
canvas.save(fig/'native_vs_model_input.jpg',quality=94);(root/'viewing_crops.json').write_text(json.dumps(metadata,indent=2)+'\n')
