// SPDX-License-Identifier: GPL-2.0-only
/* Experimental Dory NT35310 panel, sequence from the pinned stock DTS. */
#include <linux/delay.h>
#include <linux/gpio/consumer.h>
#include <linux/module.h>
#include <linux/of.h>
#include <drm/drm_connector.h>
#include <drm/drm_modes.h>
#include <drm/drm_mipi_dsi.h>
#include <drm/drm_panel.h>
struct dory_packet { u8 type, delay, len, data[40]; };
#include "dory-nt35310-seq.h"
struct dory_panel { struct drm_panel panel; struct mipi_dsi_device *dsi; struct gpio_desc *reset; };
static struct dory_panel *to_dory(struct drm_panel *panel)
{ return container_of(panel, struct dory_panel, panel); }
static int send(struct dory_panel *p,const struct dory_packet *seq,size_t n)
{
	size_t i;
	for(i=0;i<n;i++) {
		struct mipi_dsi_msg msg={.channel=p->dsi->channel,.type=seq[i].type,
			.tx_buf=seq[i].data,.tx_len=seq[i].len};
		ssize_t ret=p->dsi->host->ops->transfer(p->dsi->host,&msg);
		if(ret<0) {
			dev_err(&p->dsi->dev,"Stage08D: DCS packet %zu command %02x failed %zd\n",i,seq[i].data[0],ret);
			return ret;
		}
		if(seq[i].delay) msleep(seq[i].delay);
	}
	return 0;
}
static int dory_prepare(struct drm_panel *panel)
{
	struct dory_panel *p=to_dory(panel);
	int ret;
	/* Host owns L18/L4/L8. Reset is active-low (stock high-low-high). */
	ret=gpiod_direction_output(p->reset,0);
	if(ret) return ret;
	msleep(10); gpiod_set_value_cansleep(p->reset,1);
	msleep(10); gpiod_set_value_cansleep(p->reset,0); msleep(10);
	ret=send(p,on_seq,ARRAY_SIZE(on_seq));
	if(ret) {
		gpiod_set_value_cansleep(p->reset,1);
		return ret;
	}
	dev_info(&p->dsi->dev,"Stage08D: NT35310 stock DCS on sequence sent\n");
	return 0;
}
static int dory_unprepare(struct drm_panel *panel)
{
	struct dory_panel *p=to_dory(panel);
	int ret=send(p,off_seq,ARRAY_SIZE(off_seq));
	gpiod_set_value_cansleep(p->reset,1);
	return ret;
}
static const struct drm_display_mode mode={
	.clock=6592, .hdisplay=280,.hsync_start=291,.hsync_end=299,.htotal=336,
	.vdisplay=280,.vsync_start=310,.vsync_end=311,.vtotal=327,
	.width_mm=30,.height_mm=30,
};
static int dory_modes(struct drm_panel *panel,struct drm_connector *connector)
{
	struct drm_display_mode *m=drm_mode_duplicate(connector->dev,&mode);
	if(!m) return -ENOMEM;
	m->type=DRM_MODE_TYPE_DRIVER|DRM_MODE_TYPE_PREFERRED;
	drm_mode_set_name(m);
	drm_mode_probed_add(connector,m);
	connector->display_info.width_mm=30;
	connector->display_info.height_mm=30;
	return 1;
}
static const struct drm_panel_funcs funcs={.prepare=dory_prepare,.unprepare=dory_unprepare,.get_modes=dory_modes};
static int dory_probe(struct mipi_dsi_device *dsi)
{
	struct device *dev=&dsi->dev;
	struct dory_panel *p=devm_drm_panel_alloc(dev,struct dory_panel,panel,&funcs,DRM_MODE_CONNECTOR_DSI);
	int ret;
	if(IS_ERR(p)) return PTR_ERR(p);
	p->dsi=dsi;
	p->reset=devm_gpiod_get(dev,"reset",GPIOD_ASIS);
	if(IS_ERR(p->reset)) return dev_err_probe(dev,PTR_ERR(p->reset),"reset GPIO\n");
	if(!dsi->host->ops||!dsi->host->ops->transfer) return -ENODEV;
	ret=drm_panel_of_backlight(&p->panel);
	if(ret) return ret;
	p->panel.prepare_prev_first=true;
	dsi->lanes=1; dsi->format=MIPI_DSI_FMT_RGB888; dsi->mode_flags=0;
	mipi_dsi_set_drvdata(dsi,p);
	drm_panel_add(&p->panel);
	ret=mipi_dsi_attach(dsi);
	if(ret) { drm_panel_remove(&p->panel); return ret; }
	dev_info(dev,"Stage08D: NT35310 command-mode attached (no modeset yet)\n");
	return 0;
}
static void dory_remove(struct mipi_dsi_device *dsi)
{
	struct dory_panel *p=mipi_dsi_get_drvdata(dsi);
	mipi_dsi_detach(dsi); drm_panel_remove(&p->panel);
}
static const struct of_device_id match[]={ {.compatible="lg,dory-nt35310"},{} };
MODULE_DEVICE_TABLE(of,match);
static struct mipi_dsi_driver dory_nt35310_driver={.probe=dory_probe,.remove=dory_remove,.driver={.name="dory-nt35310",.of_match_table=match}};
module_mipi_dsi_driver(dory_nt35310_driver);
MODULE_LICENSE("GPL");
