"""Optional public-provider smoke check. No Core credentials, environment files or production endpoints."""
import asyncio
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from astra_core.observatory import Observatory


async def main():
    cache = Path(__file__).resolve().parents[1] / 'build/observatory-live-check'
    service = Observatory(cache)
    try:
        catalog = await service.catalog()
        checks = []
        for source in catalog['sources']:
            item = next((item for item in catalog['items'] if item['source'] == source['id']), None)
            check = {'source': source['id'], 'status': source['status'], 'fetched_at': source['fetched_at']}
            if item:
                for size in ('thumbnail', 'full'):
                    try:
                        image = await service.media(item[size])
                        check[size] = {'type': image[1], 'bytes': len(image[0])} if image else 'unavailable'
                    except Exception as error:
                        check[size] = type(error).__name__
                check['time_label'] = item['time_label']
            checks.append(check)
        report = {'catalog': catalog, 'checks': checks}
        (cache / 'report.json').write_text(json.dumps(report, indent=2))
        print(json.dumps(checks, indent=2))
        print(f"{len(catalog['items'])} public imagery records; report: {cache / 'report.json'}")
    finally:
        await service.close()


if __name__ == '__main__':
    asyncio.run(main())
