#!/usr/bin/env python3
"""09C3B: reserve a separate RAM-only diagnostic buffer and log reset paths."""
from pathlib import Path
p=Path("linux-6.18/arch/arm/boot/dts/qcom/qcom-apq8026-lg-dory.dts")
s=p.read_text()
a='		stock_crashlog: crashlog@1ff00000 {'
assert s.count(a)==1 and 'reg = <0x0 0x20000000>;' in s
assert 'ramoops@1fe00000' not in s
s=s.replace(a,'''		/* Experimental extra 1 MiB in normal DRAM, not stock crashlog.
		 * Retention across bootloader/EDL is not guaranteed. */
		ramoops@1fe00000 {
			compatible = "ramoops";
			reg = <0x1fe00000 0x100000>;
			no-map;
			record-size = <0x20000>;
			console-size = <0x40000>;
			pmsg-size = <0x10000>;
			max-reason = <0x7fffffff>;
		};

'''+a)
p.write_text(s)
p=Path("linux-6.18/drivers/power/reset/msm-poweroff.c")
s=p.read_text()
a='	writel(0, msm_ps_hold);'
assert s.count(a)==1
s=s.replace(a,'	pr_emerg("Stage09C3B: PS_HOLD callback entered\\n");\n'+a)
a='static int msm_restart_probe(struct platform_device *pdev)'
assert s.count(a)==1
s=s.replace(a,'''static int dory_restart_trace(struct sys_off_data *data)
{
	pr_emerg("Stage09C3B: restart handler requested\\n");
	return do_msm_poweroff(data);
}

'''+a)
assert s.count('128, do_msm_poweroff, NULL);')==1
s=s.replace('128, do_msm_poweroff, NULL);','128, dory_restart_trace, NULL);')
p.write_text(s)
p=Path("linux-6.18/drivers/watchdog/qcom-wdt.c")
s=p.read_text()
a='	watchdog_notify_pretimeout(wdd);'
assert s.count(a)==1
s=s.replace(a,'	pr_emerg("Stage09C3B: Qualcomm watchdog pretimeout (bark)\\n");\n'+a)
a='	timeout = 128 * wdt->rate / 1000;'
assert s.count(a)==1
s=s.replace(a,'	pr_emerg("Stage09C3B: Qualcomm watchdog restart callback\\n");\n'+a)
a='	ret = devm_watchdog_register_device(dev, &wdt->wdd);'
assert s.count(a)==1
s=s.replace(a,'''	dev_info(dev, "Stage09C3B: watchdog running=%d bootstatus=0x%x timeout=%u pretimeout=%u\\n",
		 qcom_wdt_is_running(&wdt->wdd), wdt->wdd.bootstatus,
		 wdt->wdd.timeout, wdt->wdd.pretimeout);
'''+a)
p.write_text(s)
print("09C3B: ramoops reservation added, reset markers only; no watchdog or SCM behavior changes")
