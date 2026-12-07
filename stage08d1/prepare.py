#!/usr/bin/env python3
"""08D-1: MDSS parent and DSI PHY clock-provider registration only.
No display DMA, panel commands, backlight, secure context or modeset."""
from pathlib import Path
import re,json,difflib
base=Path("linux-6.18")
stock=Path("stock/arch/arm/boot/dts")
panel=(stock/"apq8026-dory/apq8026-dory-panel.dtsi").read_text()
common=(stock/"qcom/msm8226-mdss.dtsi").read_text()
iommu=(stock/"qcom/msm-iommu-v1.dtsi").read_text()
override=(stock/"qcom/msm8226-iommu.dtsi").read_text()
assert 'qcom,dsi-pref-prim-pan = <&dsi_nt35310_280p_cmd>;' in panel
assert 'vdd-supply = <&pm8226_l18>;' in panel
assert 'vddio-supply = <&pm8226_l8>;' in common
assert 'vdda-supply = <&pm8226_l4>;' in common
assert 'qcom,supply-min-voltage = <1800000>;' in common
nt=panel.split("dsi_nt35310_280p_cmd:",1)[1].split("dsi_lgd_nano_240_cmd:",1)[0]
def prop(name):
    return int(re.search(re.escape(name)+r'\s*=\s*<\s*(\d+)\s*>;',nt).group(1))
assert prop("qcom,mdss-dsi-panel-width")==280
assert prop("qcom,mdss-dsi-panel-height")==280
assert prop("qcom,mdss-dsi-bpp")==24
assert prop("qcom,mdss-dsi-panel-framerate")==60
assert 'qcom,mdss-dsi-panel-type = "dsi_cmd_mode";' in nt
assert 'qcom,mdss-dsi-lane-0-state;' in nt
assert not re.search(r'qcom,mdss-dsi-lane-[123]-state;',nt)
def packets(name):
    raw=re.search(re.escape(name)+r'\s*=\s*\[(.*?)\];',nt,re.S).group(1)
    raw=re.sub(r'/\*.*?\*/','',raw,flags=re.S)
    data=bytes.fromhex(raw)
    result=[]
    while data:
        assert len(data)>=7
        typ,last,vc,ack,delay,hi,lo=data[:7]
        size=hi*256+lo
        assert size and len(data)>=7+size
        assert typ in (0x05,0x15,0x39) and vc==0
        result.append(dict(type=hex(typ),last=last,vc=vc,ack=ack,delay_ms=delay,payload=data[7:7+size].hex()))
        data=data[7+size:]
    return result
mdp=iommu.split("mdp_iommu:",1)[1].split("venus_iommu:",1)[0]
assert 'reg = <0xfd928000 0x10000>;' in mdp
assert 'reg = <0xfd930000 0x1000>;' in mdp
assert 'qcom,secure-context;' in mdp
assert 'qcom,iommu-secure-id = <1>;' in mdp
assert '&mdp_iommu' in override
out=Path("out")
evidence={
 "stock_commit":"04a77e80d63a6b792970c8567447f70d76ac7be4",
 "panel":"NT35310","mode":"command","lanes":1,"width":280,"height":280,
 "refresh_hz":60,"bpp":24,"panel_on_packets":packets("qcom,mdss-dsi-on-command"),
 "panel_off_packets":packets("qcom,mdss-dsi-off-command"),
 "timings":{k:prop("qcom,mdss-dsi-"+k) for k in ("h-front-porch","h-back-porch","h-pulse-width","v-front-porch","v-back-porch","v-pulse-width")},
 "stock_rails":{"vdd":"L18 3.0-3.3 V","vddio":"L8 1.8 V","vdda":"L4 1.2 V"},
 "display_iommu":{"base":"0xfd928000","nonsecure_context":"0xfd930000","secure_contexts_present":True,"enabled":False},
 "backlight":"LM3530; remain disabled, board-revision GPIO must be checked",
 "note":"Stock panel commands collected for evidence only; not transmitted. PHY vddio mapping uses stock DSI vddio L8 and upstream 28nm regulator name. No scanout."
}
(out/"stage08d1-display-evidence.json").write_text(json.dumps(evidence,indent=2)+"\n")
diff=[]
def edit(p,fn):
    old=p.read_text()
    new=fn(old)
    assert new!=old,p
    diff.extend(difflib.unified_diff(old.splitlines(True),new.splitlines(True),fromfile="a/"+str(p),tofile="b/"+str(p)))
    p.write_text(new)
def once(s,a,b):
    assert s.count(a)==1,a
    return s.replace(a,b,1)
dts=base/"arch/arm/boot/dts/qcom/qcom-apq8026-lg-dory.dts"
def board(s):
    s=once(s,'&mdss {\n\tstatus = "disabled";\n};','&mdss {\n\tstatus = "okay";\n};')
    return s+"""
/* 08D-1: register MDSS parent and PHY PLL provider only.
 * Do not start MDP scanout before a proper display IOMMU is available.
 * No panel, host, GPIO reset, backlight or guessed secure mappings. */
&rpm_requests {
    regulators {
        pm8226_l8: l8 {
            regulator-min-microvolt = <1800000>;
            regulator-max-microvolt = <1800000>;
        };
    };
};
&mdss_mdp {
    status = "disabled";
};
&mdss_dsi0 {
    status = "disabled";
};
&mdss_dsi0_phy {
    vddio-supply = <&pm8226_l8>;
    status = "okay";
};
"""
edit(dts,board)
p=base/"drivers/gpu/drm/msm/dsi/phy/dsi_phy.c"
def phy(s):
    # Linux 6.18 includes a literal C newline escape in dev_err_probe.
    a=r'''	if (ret)
		return dev_err_probe(dev, ret,
				     "Failed to register clk provider\n");

	return 0;
}'''
    b=a.replace("\n\treturn 0;", '\n\tdev_info(dev, "Stage08D1: DSI PHY clock provider registered\\n");\n\treturn 0;')
    return once(s,a,b)
edit(p,phy)
(out/"stage08d1-display.diff").write_text("".join(diff))
print("Stage08D1: MDSS parent and 28nm PHY provider only; no scanout.")
