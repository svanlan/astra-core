"""Optional public-provider verification. No production endpoints, cookies or credentials.
Downloads the published NOAA loop frames and official recorded receiver samples.
Metadata/bytes do not prove video/audio playback; Fire/client probes are separate.
"""
import asyncio
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from astra_core.observatory import Observatory
from astra_core.media import MediaSources

async def main():
    root=Path(__file__).resolve().parents[1]
    service=Observatory(root/'build/milestone7-provider-check')
    media=MediaSources(service)
    try:
        catalog=await media.catalog()
        checks=[]
        for source in catalog['sources']:
            row={key:source.get(key) for key in ('id','engine','classification','available','status','checked_at')}
            if source.get('thumbnail'):
                try:
                    image=await service.media(source['thumbnail'])
                    row['thumbnail_bytes']=len(image[0]) if image else 0
                except Exception as error:row['thumbnail_error']=type(error).__name__
            if source['engine']=='recording':
                data=await media.audio(source['id'])
                (root/'build'/ (source['id']+'.mp3')).write_bytes(data)
                row['verified_recording_bytes']=len(data)
            if source['engine']=='sequence':
                async def frame(item):
                    try:return bool(await service.media(item['media']))
                    except Exception:return False
                results=await asyncio.gather(*(frame(item) for item in source['frames']))
                row['verified_frames']=sum(results)
                row['published_frames']=len(results)
            print(json.dumps(row),flush=True)
            checks.append(row)
        report={'catalog':catalog,'checks':checks,'playback_claim':'Metadata/byte verification only. Actual Fire playback evidence is captured by the separate probes.'}
        (service.cache/'report.json').write_text(json.dumps(report,indent=2))
        print(service.cache/'report.json',flush=True)
    finally:await service.close()

if __name__=='__main__':asyncio.run(main())
