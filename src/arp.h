#ifndef _ARP_H_
#define _ARP_H_

/* start the periodic ARP announcements (gratuitous ARP + request to the gateway) */
void USER_FUNC arp_init(void);

/* period of the announcements in minutes, from the config (default when unset or invalid) */
int USER_FUNC arp_period_minutes(void);

#endif
