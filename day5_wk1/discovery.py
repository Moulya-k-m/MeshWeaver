
import asyncio
import json
import logging

from security import sign, verify


class Discovery(asyncio.DatagramProtocol):

    def __init__(self, node_id, tcp_port, table, on_event, discovery_port):
        self.node_id = node_id
        self.tcp_port = tcp_port
        self.table = table
        self.on_event = on_event
        self.discovery_port = discovery_port
        self.transport = None

    def connection_made(self, transport):
        self.transport = transport
        logging.info(
            "[%s] UDP discovery listening on %s",
            self.node_id[:8],
            self.discovery_port
        )

    def datagram_received(self, data, addr):
        logging.info(
            "[%s] Received UDP packet from %s",
            self.node_id[:8],
            addr
        )

        try:
            msg = json.loads(data.decode())

            if not verify(msg):
                logging.warning(
                    "[%s] Invalid signature from %s",
                    self.node_id[:8],
                    addr
                )
                return

            if msg.get("type") != "ANNOUNCE":
                return

            sender_id = msg.get("node_id")
            sender_port = msg.get("tcp_port")

            if not isinstance(sender_id, str):
                return

            if (
                not isinstance(sender_port, int)
                or isinstance(sender_port, bool)
                or not 1 <= sender_port <= 65535
            ):
                return

            if sender_id == self.node_id:
                return

            event = self.table.update(
                sender_id,
                addr[0],
                sender_port
            )

            logging.info(
                "[%s] Discovered peer %s: %s",
                self.node_id[:8],
                sender_id[:8],
                event
            )

            if event:
                self.on_event(event, sender_id)

            known_peers = msg.get("peers", [])

            if not isinstance(known_peers, list):
                return

            for peer in known_peers[:50]:

                if not isinstance(peer, dict):
                    continue

                peer_id = peer.get("node_id")
                peer_host = peer.get("host")
                peer_port = peer.get("tcp_port")

                if not isinstance(peer_id, str):
                    continue

                if peer_id == self.node_id or peer_id == sender_id:
                    continue

                if not isinstance(peer_host, str):
                    continue

                if (
                    not isinstance(peer_port, int)
                    or isinstance(peer_port, bool)
                    or not 1 <= peer_port <= 65535
                ):
                    continue

                self.table.learn_indirect(
                    peer_id,
                    peer_host,
                    peer_port
                )

        except (ValueError, KeyError, TypeError):
            logging.exception(
                "[%s] Invalid discovery packet from %s",
                self.node_id[:8],
                addr
            )

    async def beacon_loop(self, seed_ports, interval=0.5):

        while True:

            payload = {
                "type": "ANNOUNCE",
                "node_id": self.node_id,
                "tcp_port": self.tcp_port,
                "peers": self.table.gossip_peers()
            }

            signed_payload = json.dumps(
                sign(payload)
            ).encode()

            targets = {
                ("127.0.0.1", port)
                for port in seed_ports
            }

            for peer in self.table.gossip_peers():

                host = peer.get("host")
                tcp_port = peer.get("tcp_port")

                if not isinstance(host, str):
                    continue

                if not isinstance(tcp_port, int):
                    continue

                if not 1 <= tcp_port <= 65535:
                    continue

                udp_port = 50000 + tcp_port % 1000
                targets.add((host, udp_port))

            for host, port in targets:

                if host == "127.0.0.1" and port == self.discovery_port:
                    continue

                logging.info(
                    "[%s] Sending beacon to %s:%s",
                    self.node_id[:8],
                    host,
                    port
                )

                self.transport.sendto(
                    signed_payload,
                    (host, port)
                )

            await asyncio.sleep(interval)
