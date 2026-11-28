"""Checksum-bound contact sheets for review, never automatic label generation."""
from pathlib import Path
from hashlib import sha256
import json
import math
from PIL import Image,ImageOps,ImageDraw,ImageFont
from .figlib_acquisition import file_hash,read_json,save_json


def image_key(row):
    return row['object_id']+':'+row['member_path']


def render_packets(catalog_path,plan_path,output_root):
    import pandas as pd
    plan=read_json(plan_path);assert file_hash(catalog_path)==plan['catalog_sha256'],'Changed image catalog'
    columns=['object_id','sequence_id','member_path','member_sha256','cache_path','capture_epoch_s','offset_from_visible_plume_s','width','height','decode_status']
    data=pd.read_parquet(catalog_path,columns=columns);bykey={image_key(r):r for r in data.to_dict('records')}
    root=Path(output_root);root.mkdir(parents=True,exist_ok=True)
    binding={'catalog_sha256':plan['catalog_sha256'],'plan_sha256':file_hash(plan_path),'renderer_sha256':file_hash(__file__)}
    owner=root/'owner.json'
    if owner.exists():assert read_json(owner)==binding,'Changed review packet specification'
    else:
        assert not any(root.iterdir()),'Unowned packet directory';save_json(owner,binding,exclusive=True)
    try:font=ImageFont.truetype('DejaVuSans.ttf',15)
    except OSError:font=ImageFont.load_default(size=15)
    cols=plan.get('columns',3);rows=plan.get('rows',3);cw=plan.get('cell_width',640);ch=plan.get('cell_height',465)
    assert 1<=cols<=4 and 1<=rows<=4 and 300<=cw<=1600 and 200<=ch<=1200
    capacity=cols*rows;manifest=[]
    for page,start in enumerate(range(0,len(plan['items']),capacity)):
        items=plan['items'][start:start+capacity];target=root/f'page-{page:03d}.jpg';receipt=root/f'page-{page:03d}.json'
        if receipt.exists():
            previous=read_json(receipt);assert previous['binding']==binding and file_hash(target)==previous['sha256'];manifest.append(previous);continue
        assert not target.exists(),'Unreceipted review page; preserve for inspection'
        canvas=Image.new('RGB',(cols*cw,rows*ch),(28,28,28));draw=ImageDraw.Draw(canvas);cells=[]
        for slot,item in enumerate(items):
            r=bykey[item['image_key']];assert r['decode_status']=='passed';source=Path(r['cache_path']);assert file_hash(source)==r['member_sha256'],'Changed source image'
            crop=item.get('crop_xyxy');x=slot%cols*cw;y=slot//cols*ch
            with Image.open(source) as im:
                im.load();im=im.convert('RGB')
                if crop:
                    assert len(crop)==4 and all(isinstance(v,int) for v in crop) and 0<=crop[0]<crop[2]<=im.width and 0<=crop[1]<crop[3]<=im.height,'Invalid review crop'
                    im=im.crop(crop)
                displayed=ImageOps.contain(im,(cw,ch-55));canvas.paste(displayed,(x+(cw-displayed.width)//2,y+50))
                size=[displayed.width,displayed.height]
            identifier=item['item_id'];draw.text((x+4,y+3),f'{identifier}  {r["sequence_id"]}',fill='white',font=font)
            draw.text((x+4,y+24),f'epoch {r["capture_epoch_s"]}  '+('ROI ONLY' if crop else 'FULL FRAME (scaled)'),fill='white',font=font)
            cells.append({'item_id':identifier,'image_key':item['image_key'],'sequence_id':r['sequence_id'],'member_sha256':r['member_sha256'],'capture_epoch_s':int(r['capture_epoch_s']),'crop_xyxy':crop,'full_frame':not bool(crop),'displayed_size':size,'source_dimensions':[int(r['width']),int(r['height'])]})
        canvas.save(target,quality=92,subsampling=0)
        result={'page_id':f'page-{page:03d}','filename':target.name,'sha256':file_hash(target),'binding':binding,'cells':cells,'labels_assigned':False}
        save_json(receipt,result,exclusive=True);manifest.append(result);print(json.dumps({'page':page,'cells':len(cells)}),flush=True)
    save_json(root/'manifest.json',{'binding':binding,'pages':manifest,'reviewed':False,'automatic_labels':False})
