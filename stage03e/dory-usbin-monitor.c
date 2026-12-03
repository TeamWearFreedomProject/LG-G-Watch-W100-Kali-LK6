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

static void dory_poll(struct work_struct *work)
{
	struct dory_vbus *d = container_of(to_delayed_work(work),
					   struct dory_vbus, poll);
	int sample = dory_read(d);

	if (sample != READ_ONCE(d->sample)) {
		/* Failed reads never assert cable presence. */
		extcon_set_state_sync(d->extcon, EXTCON_USB, sample == 1);
		WRITE_ONCE(d->sample, sample);
		dev_info(d->dev, "USBIN sample=%d\n", sample);
	}
	schedule_delayed_work(&d->poll, msecs_to_jiffies(250));
}

static ssize_t sample_show(struct device *dev, struct device_attribute *attr,
			   char *buf)
{
	struct dory_vbus *d = dev_get_drvdata(dev);

	return sysfs_emit(buf, "%d\n", READ_ONCE(d->sample));
}
static DEVICE_ATTR_RO(sample);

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
	d->sample = dory_read(d);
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
	ret = device_create_file(dev, &dev_attr_sample);
	if (ret)
		return ret;
	INIT_DELAYED_WORK(&d->poll, dory_poll);
	ret = devm_add_action_or_reset(dev, dory_stop, d);
	if (ret) {
		device_remove_file(dev, &dev_attr_sample);
		return ret;
	}
	dev_info(dev, "initial USBIN sample=%d\n", d->sample);
	schedule_delayed_work(&d->poll, msecs_to_jiffies(250));
	return 0;
}

static void dory_remove(struct platform_device *pdev)
{
	device_remove_file(&pdev->dev, &dev_attr_sample);
}

static const struct of_device_id dory_match[] = {
	{ .compatible = "lg,dory-usbin-monitor" },
	{ }
};
MODULE_DEVICE_TABLE(of, dory_match);

static struct platform_driver dory_driver = {
	.probe = dory_probe,
	.remove = dory_remove,
	.driver = {
		.name = "dory-usbin-monitor",
		.of_match_table = dory_match,
	},
};
module_platform_driver(dory_driver);
MODULE_LICENSE("GPL");
