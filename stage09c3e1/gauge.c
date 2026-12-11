// SPDX-License-Identifier: GPL-2.0-only
/*
 * Dory REV_11 MAX17050 passive telemetry.
 * Deliberately NOT a replacement for a validated battery/charger driver.
 * No chip configuration, alert changes, calibration, or model programming.
 */
#include <linux/device.h>
#include <linux/i2c.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/power/max17042_battery.h>
#include <linux/sysfs.h>

static ssize_t snapshot_show(struct device *dev,
                             struct device_attribute *attr, char *buf)
{
	struct i2c_client *client = to_i2c_client(dev);
	int status, version, voltage, temp, soc;

	status = i2c_smbus_read_word_data(client, MAX17042_STATUS);
	if (status < 0)
		return status;
	version = i2c_smbus_read_word_data(client, MAX17042_DevName);
	if (version < 0)
		return version;
	voltage = i2c_smbus_read_word_data(client, MAX17042_VCELL);
	if (voltage < 0)
		return voltage;
	temp = i2c_smbus_read_word_data(client, MAX17042_TEMP);
	if (temp < 0)
		return temp;
	soc = i2c_smbus_read_word_data(client, MAX17042_RepSOC);
	if (soc < 0)
		return soc;

	return sysfs_emit(buf,
		"STATUS_RAW=0x%04x\nDEVNAME_RAW=0x%04x\n"
		"VCELL_RAW=0x%04x\nVOLTAGE_UV=%d\nTEMP_RAW=0x%04x\n"
		"GAUGE_TEMP_MC=%d\nREPSOC_RAW=0x%04x\nREPSOC_PERCENT_X100=%d\n"
		"MODEL_CALIBRATION=UNVERIFIED\n",
		status, version, voltage, voltage * 625 / 8, temp,
		((int)(s16)temp * 1000) / 256, soc, soc * 100 / 256);
}
static DEVICE_ATTR_RO(snapshot);

static struct attribute *dory_gauge_attrs[] = {
	&dev_attr_snapshot.attr,
	NULL
};
ATTRIBUTE_GROUPS(dory_gauge);

static int dory_gauge_probe(struct i2c_client *client)
{
	if (!i2c_check_functionality(client->adapter, I2C_FUNC_SMBUS_WORD_DATA))
		return -EOPNOTSUPP;
	dev_info(&client->dev, "Stage09C3E1: passive MAX17050 telemetry; calibration unverified\n");
	return 0;
}

static const struct of_device_id dory_gauge_match[] = {
	{ .compatible = "lg,dory-max17050-readonly" },
	{ }
};
MODULE_DEVICE_TABLE(of, dory_gauge_match);
static struct i2c_driver dory_gauge_driver = {
	.driver = {
		.name = "dory-max17050-readonly",
		.of_match_table = dory_gauge_match,
		.dev_groups = dory_gauge_groups,
	},
	.probe = dory_gauge_probe,
};
module_i2c_driver(dory_gauge_driver);
MODULE_LICENSE("GPL");
