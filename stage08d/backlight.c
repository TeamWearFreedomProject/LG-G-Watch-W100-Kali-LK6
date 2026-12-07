// SPDX-License-Identifier: GPL-2.0-only
/* Dory REV_11 LM3530: stock board wiring, manual mode only.
 * Register layout follows Linux drivers/leds/leds-lm3530.c.
 * No power at probe, initial brightness 16, stock cap 96. */
#include <linux/backlight.h>
#include <linux/delay.h>
#include <linux/fb.h>
#include <linux/gpio/consumer.h>
#include <linux/i2c.h>
#include <linux/module.h>
#include <linux/of.h>
struct dory_bl { struct i2c_client *client; struct gpio_desc *enable; bool on; };
static int dory_bl_update(struct backlight_device *bd)
{
	struct dory_bl *p=bl_get_data(bd);
	int level=backlight_get_brightness(bd), ret;
	if (!level) {
		if (p->on) {
			i2c_smbus_write_byte_data(p->client,0xa0,0);
			i2c_smbus_write_byte_data(p->client,0x10,0);
			gpiod_set_value_cansleep(p->enable,0);
			p->on=false;
		}
		return 0;
	}
	if (level>96) return -EINVAL;
	if (!p->on) {
		ret=gpiod_direction_output(p->enable,1);
		if(ret) return ret;
		msleep(10);
		/* Manual I2C, stock max-current code 2, linear ramp law 1. */
		ret=i2c_smbus_write_byte_data(p->client,0x20,0);
		if(ret<0) goto fail;
		ret=i2c_smbus_write_byte_data(p->client,0x30,0);
		if(ret<0) goto fail;
		ret=i2c_smbus_write_byte_data(p->client,0xa0,level);
		if(ret<0) goto fail;
		ret=i2c_smbus_write_byte_data(p->client,0x10,0x0b);
		if(ret<0) goto fail;
		p->on=true;
		dev_info(&p->client->dev,"Stage08D: LM3530 enabled, level %d\n",level);
		return 0;
	}
	ret=i2c_smbus_write_byte_data(p->client,0xa0,level);
	if(ret>=0) return 0;
fail:
	gpiod_set_value_cansleep(p->enable,0);
	p->on=false;
	return ret;
}
static const struct backlight_ops ops={.update_status=dory_bl_update};
static int dory_bl_probe(struct i2c_client *client)
{
	struct device *dev=&client->dev;
	struct dory_bl *p;
	struct backlight_device *bd;
	struct backlight_properties props={.type=BACKLIGHT_RAW,.max_brightness=96,
		.brightness=16,.power=FB_BLANK_POWERDOWN};
	if (!i2c_check_functionality(client->adapter,I2C_FUNC_SMBUS_BYTE_DATA))
		return -EOPNOTSUPP;
	p=devm_kzalloc(dev,sizeof(*p),GFP_KERNEL);
	if(!p) return -ENOMEM;
	p->client=client;
	p->enable=devm_gpiod_get(dev,"enable",GPIOD_ASIS);
	if(IS_ERR(p->enable)) return dev_err_probe(dev,PTR_ERR(p->enable),"enable GPIO\n");
	bd=devm_backlight_device_register(dev,"dory-lm3530",dev,p,&ops,&props);
	if(IS_ERR(bd)) return PTR_ERR(bd);
	i2c_set_clientdata(client,bd);
	dev_info(dev,"Stage08D: LM3530 registered, no power change at probe\n");
	return 0;
}
static void dory_bl_remove(struct i2c_client *client)
{
	struct backlight_device *bd=i2c_get_clientdata(client);
	backlight_disable(bd);
}
static const struct of_device_id match[]={ {.compatible="lg,dory-lm3530"},{} };
MODULE_DEVICE_TABLE(of,match);
static struct i2c_driver dory_lm3530_driver={.probe=dory_bl_probe,.remove=dory_bl_remove,
	.driver={.name="dory-lm3530",.of_match_table=match}};
module_i2c_driver(dory_lm3530_driver);
MODULE_LICENSE("GPL");
