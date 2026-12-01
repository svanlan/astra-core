"""Read-only MA capability check. NOT a YouTube Music playback proof or a stream extractor.

Use only against a Music Assistant server you have intentionally installed/configured.
Account cookies stay in MA; this utility never requests/exports them or installs services.
"""
import argparse
import json
from pathlib import Path
import stat
from urllib.parse import urlsplit
import httpx


def inspect(server, token=None, client=None):
    parts=urlsplit(server)
    if parts.scheme not in ('http','https') or not parts.hostname or parts.username or parts.password or parts.query or parts.fragment or parts.path not in ('','/'):
        raise ValueError('Supply only the Music Assistant base URL, without credentials or a path.')
    if parts.port == 8765:
        raise ValueError('Port 8765 is ASTRA Core, not a Music Assistant server.')
    own=client is None
    client=client or httpx.Client(timeout=8,follow_redirects=False)
    report={'playback_proven':False,'music_ui_must_remain_gated':True}
    try:
        info=client.get(server.rstrip('/')+'/info')
        report['info_http_status']=info.status_code
        report['server_reachable']=info.is_success
        if token:
            response=client.post(server.rstrip('/')+'/api',headers={'Authorization':'Bearer '+token},
                json={'command':'players/all','args':{}})
            report['players_api_http_status']=response.status_code
            if response.is_success:
                result=response.json()
                players=result.get('result',result) if isinstance(result,dict) else result
                report['registered_player_count']=len(players) if isinstance(players,(list,dict)) else 0
        report['next_step']='Register an actual Fire/Qt Sendspin receiver, then prove decoded audio for a real YouTube Music item. Listing players is not playback.'
        return report
    finally:
        if own:client.close()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--server',required=True,help='Existing Music Assistant base URL (not ASTRA Core).')
    parser.add_argument('--token-file',type=Path,help='Optional private file containing an MA API token, not YouTube cookies.')
    args=parser.parse_args()
    token=None
    if args.token_file:
        if stat.S_IMODE(args.token_file.stat().st_mode) != 0o600:
            parser.error('The optional token file must have mode 0600.')
        token=args.token_file.read_text().strip()
        if not 16<=len(token)<=8192 or '\n' in token or '\r' in token:parser.error('Invalid token file format.')
    try:
        print(json.dumps(inspect(args.server,token),indent=2))
    except (httpx.HTTPError,ValueError,OSError):
        print(json.dumps({'server_reachable':False,'playback_proven':False,'music_ui_must_remain_gated':True,
                          'error':'Music Assistant unavailable or configuration invalid. No credentials or raw server response are printed.'}))
        raise SystemExit(2)


if __name__=='__main__':main()
