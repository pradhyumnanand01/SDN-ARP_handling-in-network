from pox.core import core
import pox.openflow.libopenflow_01 as of
from pox.lib.packet import arp
from pox.lib.packet import ethernet

log = core.getLogger()

# Global ARP table
arp_table = {}


def _handle_PacketIn(event):
    packet = event.parsed
    in_port = event.port

    if not packet.parsed:
        return

    # ---------------- MAC LEARNING ----------------
    if not hasattr(_handle_PacketIn, "mac_table"):
        _handle_PacketIn.mac_table = {}

    mac_table = _handle_PacketIn.mac_table
    mac_table[packet.src] = in_port

    # ---------------- ARP HANDLING ----------------
    if packet.type == ethernet.ARP_TYPE:
        arp_packet = packet.payload

        arp_table[arp_packet.protosrc] = arp_packet.hwsrc

        if arp_packet.opcode == arp.REQUEST:
            if arp_packet.protodst in arp_table:
                mac = arp_table[arp_packet.protodst]

                log.info("Sending ARP Reply: %s is at %s",
                         arp_packet.protodst, mac)

                arp_reply = arp()
                arp_reply.opcode = arp.REPLY
                arp_reply.hwsrc = mac
                arp_reply.hwdst = arp_packet.hwsrc
                arp_reply.protosrc = arp_packet.protodst
                arp_reply.protodst = arp_packet.protosrc

                eth = ethernet()
                eth.type = ethernet.ARP_TYPE
                eth.src = mac
                eth.dst = arp_packet.hwsrc
                eth.payload = arp_reply

                msg = of.ofp_packet_out()
                msg.data = eth.pack()
                msg.actions.append(of.ofp_action_output(port=in_port))
                event.connection.send(msg)
                return

    # ---------------- NORMAL FORWARDING ----------------
    if packet.dst in mac_table:
        out_port = mac_table[packet.dst]
    else:
        out_port = of.OFPP_FLOOD

    msg = of.ofp_packet_out()
    msg.data = event.ofp
    msg.actions.append(of.ofp_action_output(port=out_port))
    event.connection.send(msg)


def _handle_ConnectionUp(event):
    log.info("Switch connected: %s", event.connection)


def launch():
    core.openflow.addListenerByName("PacketIn", _handle_PacketIn)
    core.openflow.addListenerByName("ConnectionUp", _handle_ConnectionUp)
