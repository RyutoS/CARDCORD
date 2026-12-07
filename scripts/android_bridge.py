# CardCord — Created by Ryuto.
"""CardCord optional Android/Termux relay for the Cardputer, using your own phone hotspot.
No credentials or Discord plaintext pass through this relay (application AES-GCM).
It forwards ONLY to the explicitly configured Tailscale IPv4 PC on port 8771.
"""
import argparse
import asyncio
import ipaddress
import contextlib
TAILNET = ipaddress.ip_network('100.64.0.0/10')
LOCAL_NETS = tuple((ipaddress.ip_network(n) for n in ('192.168.0.0/16', '172.16.0.0/12', '10.0.0.0/8')))
slots = asyncio.Semaphore(8)

async def relay(reader, writer, host):
    remote_writer = None
    acquired = False
    try:
        ip = ipaddress.ip_address(writer.get_extra_info('peername')[0])
        if not any((ip in n for n in LOCAL_NETS)):
            return
        if slots.locked():
            return
        await slots.acquire()
        acquired = True
        remote_reader, remote_writer = await asyncio.wait_for(asyncio.open_connection(host, 8771), 5)

        async def pipe(r, w):
            while (data := (await r.read(65536))):
                w.write(data)
                await w.drain()
        tasks = [asyncio.create_task(pipe(reader, remote_writer)), asyncio.create_task(pipe(remote_reader, writer))]
        done, pending = await asyncio.wait(tasks, timeout=30, return_when=asyncio.FIRST_COMPLETED)
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
    except (OSError, asyncio.TimeoutError):
        pass
    finally:
        if acquired:
            slots.release()
        writer.close()
        if remote_writer:
            remote_writer.close()
        with contextlib.suppress(Exception):
            await writer.wait_closed()
        if remote_writer:
            with contextlib.suppress(Exception):
                await remote_writer.wait_closed()

async def main(host, bind):
    server = await asyncio.start_server(lambda r, w: relay(r, w, host), bind, 8771)
    print(f'Relay privado: {bind}:8771 -> {host}:8771. Ctrl+C para fechar.', flush=True)
    async with server:
        await server.serve_forever()
if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('pc_tailscale_ip')
    p.add_argument('--bind', required=True, help='IP do hotspot do seu celular')
    args = p.parse_args()
    if ipaddress.ip_address(args.pc_tailscale_ip) not in TAILNET:
        p.error('Informe IPv4 Tailscale do PC (100.64.0.0/10)')
    bind = ipaddress.ip_address(args.bind)
    if not any((bind in n for n in LOCAL_NETS)):
        p.error('Informe IP local do hotspot')
    try:
        asyncio.run(main(args.pc_tailscale_ip, args.bind))
    except KeyboardInterrupt:
        pass
