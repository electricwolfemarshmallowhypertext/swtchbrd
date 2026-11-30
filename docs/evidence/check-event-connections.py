"""Run via stdin inside the isolated evaluation container only; no public endpoint."""
import asyncio,json
import httpx
async def main():
    base='http://127.0.0.1:18937'
    async with httpx.AsyncClient(timeout=10,trust_env=False) as client:
        response=await client.post(base+'/api/sessions',headers={'x-swtchbrd':'1'},json={})
        response.raise_for_status()
        sid=response.json()['session']['id']
        streams=[]
        try:
            for _ in range(4):
                streams.append(await client.send(client.build_request('GET',base+'/api/sessions/'+sid+'/events'),stream=True))
            denied=await client.get(base+'/api/sessions/'+sid+'/events')
            result={'admitted_statuses':[r.status_code for r in streams],'fifth_status':denied.status_code,'retry_after':denied.headers.get('retry-after')}
            assert result['admitted_statuses']==[200]*4 and denied.status_code==429
        finally:
            for stream in streams: await stream.aclose()
        for _ in range(30):
            state=(await client.get(base+'/__evaluation/state')).json()
            if state['event_streams']==0: break
            await asyncio.sleep(.1)
        result['after_disconnect']=state
        assert state['event_streams']==0
        print(json.dumps(result))
asyncio.run(main())
