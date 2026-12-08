#!/usr/bin/env python3
"""Stage09A: RAM-boot, default read-only, physical sector write fence."""
from pathlib import Path
import difflib,json
p=Path("linux-6.18/drivers/mmc/core/block.c")
old=p.read_text()
s=old
def once(s,a,b):
    assert s.count(a)==1,repr(a)
    return s.replace(a,b,1)
s=once(s,"#include <linux/rpmb.h>\n","#include <linux/rpmb.h>\n#include <linux/of.h>\n")
s=once(s,"\tunsigned int\tread_only;\n","\tunsigned int\tread_only;\n\tbool dory_userdata_candidate;\n")
s=once(s,"md->read_only = 1; /* Dory Stage 06: diagnostic block disks only */",r'''/* Only the exact Dory main eMMC geometry may be explicitly unlocked.
	 * Keep card-level write protection and boot/RPMB areas intact. */
	md->dory_userdata_candidate =
		of_machine_is_compatible("lg,dory") &&
		mmc_card_mmc(card) && card->host->index == 0 &&
		area_type == MMC_BLK_DATA_AREA_MAIN && part_type == 0 &&
		size == 7634944 && !mmc_blk_readonly(card);
	md->read_only = !md->dory_userdata_candidate;''')
s=once(s,"\tset_disk_ro(md->disk, md->read_only || default_ro);",
r'''	/* Still read-only at every boot, even on the candidate disk.
	 * An explicit force_ro=0 is needed after userspace geometry checks. */
	set_disk_ro(md->disk, true);''')
# All I/O addresses in the MMC queue are absolute 512-byte sectors.
# Reject the whole request if any sector would fall outside userdata.
a="enum mmc_issued mmc_blk_mq_issue_rq(struct mmc_queue *mq, struct request *req)\n"
s=once(s,a,r'''#define DORY_DATA_FIRST ((sector_t)1268736)
#define DORY_DATA_END ((sector_t)7633920)

static bool dory_userdata_write_allowed(struct mmc_blk_data *md,
					struct request *req)
{
	sector_t first = blk_rq_pos(req);
	sector_t count = blk_rq_sectors(req);

	return md->dory_userdata_candidate && !get_disk_ro(md->disk) &&
		md->part_type == 0 && get_capacity(md->disk) == 7634944 &&
		count && first >= DORY_DATA_FIRST && first < DORY_DATA_END &&
		count <= DORY_DATA_END - first;
}

'''+a)
a="\tret = mmc_blk_part_switch(card, md->part_type);\n\tif (ret)\n\t\treturn MMC_REQ_FAILED_TO_START;\n"
s=once(s,a,r'''	/* Stage09A: deny discard/trim/secure erase and all driver-out
	 * commands. Reads, status queries and cache flush remain possible.
	 * This is a diagnostic accident-prevention policy, not a security
	 * boundary against a privileged kernel or alternative boot image. */
	switch (req_op(req)) {
	case REQ_OP_READ:
	case REQ_OP_FLUSH:
		break;
	case REQ_OP_DRV_IN:
		if (req_to_mmc_queue_req(req)->drv_op == MMC_DRV_OP_GET_CARD_STATUS ||
		    req_to_mmc_queue_req(req)->drv_op == MMC_DRV_OP_GET_EXT_CSD)
			break;
		fallthrough;
	case REQ_OP_WRITE:
		if (req_op(req) == REQ_OP_WRITE &&
		    dory_userdata_write_allowed(md, req))
			break;
		fallthrough;
	default:
		pr_warn_ratelimited("Stage09A: denied MMC op %u sector %llu count %u\n",
			req_op(req), (unsigned long long)blk_rq_pos(req),
			blk_rq_sectors(req));
		return MMC_REQ_FAILED_TO_START;
	}

'''+a)
s=once(s,"\tset_capacity(md->disk, size);\n",r'''	set_capacity(md->disk, size);
	if (md->dory_userdata_candidate)
		pr_info("Stage09A: userdata write fence [%llu,%llu), default read-only\n",
			(unsigned long long)DORY_DATA_FIRST,
			(unsigned long long)DORY_DATA_END);
''')
assert s.count("if (cmd == MMC_IOC_CMD || cmd == MMC_IOC_MULTI_CMD)")==2
p.write_text(s)
out=Path("out")
(out/"stage09a-storage.diff").write_text("".join(difflib.unified_diff(old.splitlines(True),s.splitlines(True),fromfile="a/drivers/mmc/core/block.c",tofile="b/drivers/mmc/core/block.c")))
# Boundary cases mirror the C predicate. These are model tests, not hardware tests.
lo,hi=1268736,7633920
def inside(start,n):
    return n>0 and lo<=start<hi and n<=hi-start
cases=[(lo,1,True),(hi-1,1,True),(lo,hi-lo,True),(lo-1,1,False),(lo-1,2,False),(hi-1,2,False),(hi,1,False),(lo,0,False),(0,1,False),(lo,2**64-1,False)]
assert all(inside(a,b)==v for a,b,v in cases)
(out/"stage09a-storage-evidence.json").write_text(json.dumps(dict(
    sector_bytes=512,disk_sectors=7634944,userdata_start=lo,userdata_sectors=hi-lo,
    userdata_end_exclusive=hi,default_read_only=True,raw_mmc_ioctl_disabled=True,
    discard_disabled=True,hardware_verified=False,boundary_model_tests=cases),indent=2)+"\n")
print("Stage09A: range fence installed; boundary model tests passed.")
