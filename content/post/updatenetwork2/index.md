---
title: 记第二次家庭网络更新
description: 小修小补
date: 2026-12-05
slug: updatenetwork2
image: https://img.genmin.icu/p/updatenetwork2/image-11.png
categories:
    - Main
    - 网络
    - 自托管
---

# 记第二次家庭网络更新

Hi，这里是 GenshinMinecraft

[<-前往本博客获取更好阅读体验->](https://genmin.icu/)

## 原因

之前我升级了一下我家的网络系统，至少换到了全家 2.5 Gbps 覆盖

详情请见: [「记一次家庭网络更新 2000mbps」](https://genmin.icu/p/updatenetwork/)

总之，更新了但是几乎不太满意，原因有几个

- 第一个就是原本为**光猫拨号**且无法更改为桥接模式，性能较为**孱弱**，并且有 IP 网段冲突，非常不好配置，[前文](https://genmin.icu/p/updatenetwork/#%E8%BD%AF%E8%B7%AF%E7%94%B1)也有提及

- 第二个就是布线太杂乱，到处飞来飞去的，观感不好
    ![alt text](https://img.genmin.icu/p/updatenetwork2/image.png)

- 第三个就是我想折腾了，这么大个机箱不太需要软路由了，直接玩 ALL IN BOOM 多好

- 第四个是因为 500R 的软路由性能也是拉跨，拨号 + 负载均衡都不太行，之后当小主机用了

## 光猫改桥接

之前我说过这光猫后台挺废物的

> 最坑人的是光猫，以前的光猫我都早破解并有超级密码了，这光猫网络上**几乎没有资料**，均无可用的，也不想去闲鱼买超级密码，就先这样吧

后面我受不了了，直接闲鱼买俩超级密码得了

![alt text](https://img.genmin.icu/p/updatenetwork2/image-1.png)

挺便宜的，加起来 4R 不到

开桥接忘记截图了，对于我这台光猫 **tewa-7160a** 和我的地区的配置来说，需要做的事情有:

1. 象征性地关闭一下 TR069 *(为什么是象征性，因为现在远控早都不是这玩意了)*
2. 上报地址随便改个 IP *(需要自己 F12 打开隐藏的控件，不细说，这才是真正的控制地点)*
3. 如果你还需要光猫拨号，第二步可以将上报地址 IP 改为拨号获取的 IP，不过这不重要
4. 关闭 Wi-Fi
5. 改网段
6. 正常改桥接即可 *(如果你有需要的话，最好是新建一个连接而不是修改原有的连接，将光猫拨号绑定到一个 LAN 口，其余三个口桥接，给自己留下挽救的空间)*

最重要就是第二步，关闭远控，我细说一下吧 *(据我所知，很多地区现在都是这样的)*

远控的关键词是 `RMS` / `Remote` 等，每个人的光猫都不一样，自己 F12 改得了，如果你不知道这都是啥，那么你也别动了

一般来说即使你有超级密码，也都是隐藏的

具体的可以参考一下这篇文章: [「免Telent/TTL屏蔽运营商新版光猫的远控、TR069和RMS，获取动态随机超级管理员密码并固化权限」](https://kenvix.com/post/block-tr069-and-rms/)

简单来说就是要让光猫访问不到 RMS 服务器，无论怎样都可以

### 验证方法

如果你不知道你是否已经做好了这些工作，我这有个超级简单的方法 (应该是独家的)

以中国移动为例，打开移动 APP，首页打开`宽带专区`

![alt text](https://img.genmin.icu/p/updatenetwork2/image-2.png)

往下滑**滑到底**，打开`宽带排障`

![alt text](https://img.genmin.icu/p/updatenetwork2/image-3.png)

等待一会，应该会检测出来:

![alt text](https://img.genmin.icu/p/updatenetwork2/image-4.png)

主要看`光猫断电`这一块，如果显示有问题则为无法控制

最后点下面的重启光猫，关注光猫是否重启。重启了就是远控没删干净，没重启就是删完了

> 这玩意可以说是运营商给你的运维工具了，重启权限非常高，只要你光猫还连着网接着远控，肯定会重启

## 软路由拨号 + 负载均衡

两个网线一连，EasePi R1 PRO 一拨号就行了

![alt text](https://img.genmin.icu/p/updatenetwork2/image-5.png)

满怀欣喜开 MWAN3 去负载均衡去了，下游测试直接给我**爆了**

![alt text](https://img.genmin.icu/p/updatenetwork2/04086937-FB79-4E93-AA02-18A676C9D44A.png)

我至今没考虑到 RK3568 跑拨号 + 负载均衡能撑爆 CPU

跑出来结果就 150MB/s，比光猫拨号 224MB/s 还慢得多，**那我开桥接得意义是**？

给我气晕了，500R 软路由这个破表现不如买个 500R 的 x86 小主机

## x86 大主机拨号 + 负载均衡

### 8125 暴力

什么破软路由给我滚一边去，直接买一堆 8125 网卡往上插

![alt text](https://img.genmin.icu/p/updatenetwork2/image-6.png)

> 折腾家庭网络就是 8125 大聚会
> USB 网卡是 8125 TO USB
> 主板是 8125 芯片的
> 软路由是 8125 引出来的网口
> PCIE 网卡是 8125
> 小主机是 8125
> 开发版是 8125
> 我家现在至少 15 块 8125

感谢 Realtek RTL8125，市场价 15R/片 和白菜差不多，让我能做到全屋 2.5G

如果你恰好财力雄厚且不想占用过多 PCIE 槽位，直接上四口 8125 也不是不行

我推荐**任何人**使用 8125，全平台**驱动支持非常好**且 8125BG 不带散热器照样跑

![alt text](https://img.genmin.icu/p/updatenetwork2/image-8.png)

可惜，PCIE 接口不够多，以后拓展空间没多少了，还想弄个显卡来着

### 系统

由于我的大主机用的还是 FnOS，当 NAS 可以，但是网络这方面还得去 CLI 慢慢搞

我曾经考虑是否换个系统，比如 PVE / Ubuntu 同时当路由和 NAS，但是算了，原因有下:

- 我的数据较多且不想搬来搬去
- PVE 需求不大，且性能损耗较大，我还有一堆 Raid 卡和 PCIE 等，直通也不好不直通也不好
- Ubuntu 无法享受到 FnOS 那样简单的文件共享，以及飞牛的相册 *(我现在强依赖)*

所以，不如在 FnOS 上修修补补

由此，**不能**再依赖 FnOS 的图形化网络配置 (这玩意甚至连个 PPPoE 都没有，只有静态 / DHCP)

![alt text](https://img.genmin.icu/p/updatenetwork2/image-7.png)

配网还是很简单的，Linux 配置比 Openwrt 还是要省心很多的，至少非常符合网管直觉

1. PPPoE 拨号
2. 防火墙分流
3. 开 DHCP / DNS

命令就不放了，总比 Openwrt 的 MWAN3 + 各种规则 好多了

#### 忠告

如果你想享受 NAT1 / 省心的配置，请你直接选择 iKuai / Openwrt 而不是 Linux *(甚至还是深度定制的 Linux)*

虽然说 FnOS 在网络配置方面和普通的 Debian 发行版也没啥区别，但是我更建议你用 Debian / Ubuntu 进行网络配置

原因就是各种系统防火墙自己有一套规则，你得**小心翼翼**动它

NAT1 在 Linux 配置较为麻烦，不过 Linux 本机肯定是 NAT1 的，下游设备的话都是 NAT3，如果你有特殊需求 *(PCDN / 游戏联机)* 直接绕道 Openwrt

### 效果

终于能跑 200MB/s + 了 

> 广西省内

![alt text](https://img.genmin.icu/p/updatenetwork2/3124859C-6D99-4C25-925E-FE7C948212E5.png)

> 十分钟安装崩铁

![alt text](https://img.genmin.icu/p/updatenetwork2/image-9.png)

> 我家跨上了「信息高速路」

![alt text](https://img.genmin.icu/p/updatenetwork2/image-10.png)

其实貌似一切折腾都回到了原点，一开始路由器拨号 + 软路由负载均衡也是这个数字...

不过至少有 NAT1 了

## 小结

本文是对前文 [「记一次家庭网络更新 2000mbps」](https://genmin.icu/p/updatenetwork/) 再折腾的小记录

总之得益于**完备的基础设施**，包括但不限于:

- 全 2.5G 环境
- Wi-Fi 7 覆盖
- 10G 光纤从入户到房间

致使本次改造只花了 45R 买三个网卡，还剩了个闲置的软路由 *(后面可能卖了)*

大概，也许，可能，到 2027 年之前不会动了吧..?