// SPDX-License-Identifier: GPL-2.0-only
/*
 * Dory experimental USB presence detector. No charger or OTG power control.
 * PM8226 USBIN peripheral 0x13, real-time IRQ status register 0x10,
 * USB-valid bit 1 (matches pm8226.dtsi and stock usbin-valid IRQ).
 */
#include <linux/bitops.h>
#include <linux/device.h>
#include <linux/extcon-provider.h>
#include <linux/jiffies.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/platform_device.h>
#include <linux/regmap.h>
#include <linux/workqueue.h>

#define DORY_USBIN_RT_STS 0x1310
#define DORY_USBIN_VALID BIT(1)

struct dory_vbus {
	struct device *dev;
	struct regmap *map;
	struct extcon_dev *extcon;
	struct delayed_work poll;
	int sample;
	int raw_sample;
	unsigned int read_errors;
	unsigned int consecutive_errors;
	unsigned int transitions;
};

static const unsigned int dory_cables[] = {
	EXTCON_USB, EXTCON_NONE,
};

static int dory_read(struct dory_vbus *d)
{
	unsigned int value;
	int ret = regmap_read(d->map, DORY_USBIN_RT_STS, &value);

	if (ret)
		return ret;
	return !!(value & DORY_USBIN_VALID);
}

/*
 * Preserve the last published state through at most two failed reads.
 * A confirmed USB disconnect is always propagated immediately.
 * The third consecutive error is fail-closed, not a permanent override.
 */
static void dory_poll(struct work_struct *work)
{
	struct dory_vbus *d = container_of(to_delayed_work(work),
					   struct dory_vbus, poll);
	int raw = dory_read(d);
	int next = raw;
	int ret;

	WRITE_ONCE(d->raw_sample, raw);
	if (raw < 0) {
		WRITE_ONCE(d->read_errors, d->read_errors + 1);
		if (d->consecutive_errors < 3)
			WRITE_ONCE(d->consecutive_errors, d->consecutive_errors + 1);
		dev_warn_ratelimited(d->dev,
			"Stage09C3E2: USBIN read failed %d (streak=%u)\n",
			raw, d->consecutive_errors);
		if (d->consecutive_errors < 3)
			goto again;
		next = 0;
	} else {
		WRITE_ONCE(d->consecutive_errors, 0);
	}
	if (next != READ_ONCE(d->sample)) {
		ret = extcon_set_state_sync(d->extcon, EXTCON_USB, next == 1);
		if (ret) {
			dev_warn_ratelimited(d->dev,
				"Stage09C3E2: extcon notify failed %d\n", ret);
			goto again;
		}
		WRITE_ONCE(d->sample, next);
		WRITE_ONCE(d->transitions, d->transitions + 1);
		dev_info(d->dev, "Stage09C3E2: USBIN published=%d raw=%d\n", next, raw);
	}
again:
	schedule_delayed_work(&d->poll, msecs_to_jiffies(250));
}

static ssize_t sample_show(struct device *dev, struct device_attribute *attr,
			   char *buf)
{
	struct dory_vbus *d = dev_get_drvdata(dev);

	return sysfs_emit(buf, "%d\n", READ_ONCE(d->sample));
}
static DEVICE_ATTR_RO(sample);

static ssize_t audit_show(struct device *dev, struct device_attribute *attr,
                          char *buf)
{
	struct dory_vbus *d = dev_get_drvdata(dev);

	return sysfs_emit(buf,
		"USBIN_PUBLISHED=%d\nUSBIN_RAW=%d\nUSBIN_READ_ERRORS=%u\n"
		"USBIN_CONSECUTIVE_ERRORS=%u\nUSBIN_TRANSITIONS=%u\n",
		READ_ONCE(d->sample), READ_ONCE(d->raw_sample),
		READ_ONCE(d->read_errors), READ_ONCE(d->consecutive_errors),
		READ_ONCE(d->transitions));
}
static DEVICE_ATTR_RO(audit);

static struct attribute *dory_usbin_attrs[] = {
	&dev_attr_sample.attr,
	&dev_attr_audit.attr,
	NULL
};
static const struct attribute_group dory_usbin_group = {
	.attrs = dory_usbin_attrs,
};

static void dory_stop(void *data)
{
	struct dory_vbus *d = data;

	cancel_delayed_work_sync(&d->poll);
}

static int dory_probe(struct platform_device *pdev)
{
	struct device *dev = &pdev->dev;
	struct dory_vbus *d;
	int ret;

	d = devm_kzalloc(dev, sizeof(*d), GFP_KERNEL);
	if (!d)
		return -ENOMEM;
	d->dev = dev;
	d->map = dev_get_regmap(dev->parent, NULL);
	if (!d->map)
		return -EPROBE_DEFER;
	d->raw_sample = dory_read(d);
	d->sample = d->raw_sample == 1;
	d->extcon = devm_extcon_dev_allocate(dev, dory_cables);
	if (IS_ERR(d->extcon))
		return PTR_ERR(d->extcon);
	ret = devm_extcon_dev_register(dev, d->extcon);
	if (ret)
		return ret;
	ret = extcon_set_state_sync(d->extcon, EXTCON_USB, d->sample == 1);
	if (ret)
		return ret;
	platform_set_drvdata(pdev, d);
	ret = devm_device_add_group(dev, &dory_usbin_group);
	if (ret)
		return ret;
	INIT_DELAYED_WORK(&d->poll, dory_poll);
	ret = devm_add_action_or_reset(dev, dory_stop, d);
	if (ret)
		return ret;
	dev_info(dev, "initial USBIN sample=%d\n", d->sample);
	schedule_delayed_work(&d->poll, msecs_to_jiffies(250));
	return 0;
}

static const struct of_device_id dory_match[] = {
	{ .compatible = "lg,dory-usbin-monitor" },
	{ }
};
MODULE_DEVICE_TABLE(of, dory_match);

static struct platform_driver dory_driver = {
	.probe = dory_probe,
	.driver = {
		.name = "dory-usbin-monitor",
		.of_match_table = dory_match,
	},
};
module_platform_driver(dory_driver);
MODULE_LICENSE("GPL");
