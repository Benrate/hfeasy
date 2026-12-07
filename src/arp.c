/*
 * Periodic ARP announcements.
 *
 * Some routers (seen with a TP-Link Archer MR600 on 2.4GHz) stop delivering
 * broadcast frames to a WiFi client that still believes it is connected: other
 * hosts can no longer resolve the module's MAC address (ARP request lost) and
 * the module becomes unreachable until the router is rebooted, although
 * unicast traffic to it would still work.
 *
 * The module therefore announces itself regularly: a gratuitous ARP (broadcast
 * "I am <my ip> at <my mac>") refreshes the ARP cache of the other hosts, and an
 * ARP request to the gateway makes the router (re)learn the module's address.
 * Both are sent by the module, so they do not depend on the broken direction.
 */

#include "hfeasy.h"
#include "lwip/netif.h"
#include "lwip/tcpip.h"
#include "netif/etharp.h"

/* period in minutes, set on the /config page (cfg.arp_period) */
#define ARP_DEFAULT_MIN		5
#define ARP_MAX_MIN		1440

int USER_FUNC arp_period_minutes(void)
{
	uint16_t m = config_get_state()->cfg.arp_period;

	/* 0 = never set, anything above the maximum = unwritten flash */
	return (m == 0 || m > ARP_MAX_MIN) ? ARP_DEFAULT_MIN : m;
}

/* runs in the lwIP tcpip thread (the stack is not thread safe) */
static void USER_FUNC arp_announce(void *ctx)
{
	struct netif *n = netif_default;

	if (n == NULL || !netif_is_up(n) || !netif_is_link_up(n) || ip_addr_isany(&n->ip_addr))
		return;

	etharp_request(n, &n->ip_addr);		/* gratuitous ARP */
	if (!ip_addr_isany(&n->gw))
		etharp_request(n, &n->gw);	/* the router learns our address */
}

static void USER_FUNC arp_thread(void *opaque)
{
	struct hfeasy_state *state = (struct hfeasy_state *) opaque;
	unsigned int tick = 0;
	uint8_t had_ip = 0;

	while (1) {
		msleep(1000);

		if (!state->has_ip) {
			had_ip = 0;
			continue;
		}
		/* just got an address: announce it quickly */
		if (!had_ip) {
			had_ip = 1;
			tick = arp_period_minutes() * 60 - 2;
		}
		/* the period is read at each tick: a change on the config page applies at once */
		if (++tick >= (unsigned int) arp_period_minutes() * 60) {
			tick = 0;
			tcpip_callback_with_block(arp_announce, NULL, 0);
		}
	}
}

void USER_FUNC arp_init(void)
{
	struct hfeasy_state *state = config_get_state();

	if (hfthread_create((PHFTHREAD_START_ROUTINE) arp_thread,
					"arp", 256, state, HFTHREAD_PRIORITIES_LOW, NULL, NULL) != HF_SUCCESS)
		u_printf("arp thread create failed!\n");
}
