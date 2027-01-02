#!/usr/bin/env python3
"""Make the fonts in assets/fonts, which only tests use: small parts of four fonts under the SIL Open Font License, for scripts
that the fonts of npkgui don't have. Needs fontTools, and the fonts of npkgui's tests/assets.lock in the folder that is given.

    tools/make_test_fonts.py ~/.cache/npkgui/assets
"""
import hashlib
import sys
from pathlib import Path

from fontTools import subset, version
from fontTools.ttLib import TTFont
import xxhash

OUT = Path(__file__).resolve().parent.parent / "assets/fonts"
SPACE = " \u00a0.,:;!?()-0123456789"
CJK = ("一丁七万三上下不与专世东中主久么义之乐也书买了争事二于云五些交产人什今介从他代以件任会传伤伟位体何作你使来例供便保信個候倒借倫值做停健備傷像價儀優允元先光免入全八公六共其具典内再写农冬冰决况冷准出分切"
       "化北医十千半华协南博卖占卡卫印危即却原去参友双反发受变口古句只叫可台史右号司合同名后向吗否告员周味命和品响哪唐商問啊善喜單嘴器四回因团园国图圆土在地场坐块坚城基堂報場塊增夏外多夜大天太夫失头女好如"
       "始字存学安完定客室家容寒对导小少就尺局山工左市年店度座建开式引张形影待後得心必志快思怎性总息您情想意感成我戰所手打扩找把抓投护报拉招持指按排接提換搜操支收改放政教数敢整文料断新方日早时明春是時晚景晴"
       "更書最月有朋服木未末本机条来板极果校样根格案桌森椅業楚概樂標模機次欢正此步死段母每比气水永江汉決没河油法注活流海消深清渡港游湖湯源溫滿演漢火灯点為热無然照煙熟爱片牛物特犬狗独猫王玩现理瑞生用由电男画界"
       "留番疑病登白百的目直相看真眼着睡知短石码确社祝神票福离种科秋秒移程空立站章童笑第等答算管箱米精系紅級細終組結給統經網緑線縣總織红纪级纸线组细终经给统绿续维缺网置美習老考者而耳职联聞聲職肉股背能脚脸腦"
       "自至致臺舞色花苦英茶草药落著蓝虫虽行街衣表被裏西要見規視覺觀见规视角解計討記設許試話認語說請課調談論講證讀變让议记许论设证评试话语说请读课谁调谢谷豆象貝負財貨買費質贵费走起超足跑路身車軍軟輕轉车转轻载"
       "输边过运近还这进远连述迷追退送适选通速造週進遊運過道達遠還郎部都配酒里重野量金鐘铁银错键長門開間關闊闻防阳陈降院除陽隊階際难雄集雑雜離難雨雪雲電需青静非面革音頁頂項順須預頭題顏風飛食飯館首香馬驚高魚"
       "鳥麗麥黃黑點龍龙")
PARTS = (
    ("Amiri-part.ttf", "amiri/Amiri-Regular.ttf", "Amiri", "OFL-1.1", "Amiri-OFL.txt",
     SPACE + "".join(map(chr, [0x60C, 0x61B, 0x61F, *range(0x621, 0x653), *range(0x660, 0x66A), 0x670, 0x200C, 0x200D]))),
    ("NotoSerifHebrew-part.ttf", "notoserifhebrew/NotoSerifHebrew[wdth,wght].ttf", "Noto Serif Hebrew", "OFL-1.1", "NotoSerifHebrew-OFL.txt",
     SPACE + "".join(map(chr, [*range(0x5B0, 0x5BD), 0x5BE, 0x5BF, 0x5C1, 0x5C2, *range(0x5D0, 0x5EB), 0x200D]))),
    ("NotoSansCJKkr-part.otf", "notosanscjk/NotoSansCJKkr-Regular.otf", "Noto Sans CJK KR", "OFL-1.1", "NotoSansCJK-OFL.txt",
     SPACE + CJK + "".join(map(chr, [*range(0x3000, 0x3003), *range(0x3041, 0x3097), *range(0x30A1, 0x30FD), *range(0xFF01, 0xFF0F)])) + "안녕하세요한국어글자입력세계"),
    ("NotoColorEmoji-part.ttf", "emoji-colr/Noto-COLRv1.ttf", "Noto Color Emoji", "OFL-1.1", "NotoColorEmoji-OFL.txt",
     "\U0001F600\U0001F44D\U0001F3FD\U0001F389\U0001F680\U0001F468\U0001F469\U0001F467\u2764\uFE0F\u200D\U0001F1E9\U0001F1EA\U0001F1EF\U0001F1F5"),
)


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    source = Path(sys.argv[1]).expanduser()
    lines = ["# file\tfamily\tversion\tlicence\tits text\tbytes\tSHA-256\tXXH64\tfrom\tcharacters"]
    for name, path, family, licence, text, characters in PARTS:
        codes = sorted(set(map(ord, characters)))
        options = subset.Options()
        options.layout_features = ["*"]
        options.name_IDs = ["*"]
        options.notdef_outline = True
        options.hinting = False
        options.recalc_timestamp = False
        font = subset.load_font(str(source / path), options)
        release = font["name"].getDebugName(5) or ""
        s = subset.Subsetter(options)
        s.populate(unicodes=codes)
        s.subset(font)
        subset.save_font(font, str(OUT / name), options)
        b = (OUT / name).read_bytes()
        have = TTFont(OUT / name).getBestCmap()
        original = hashlib.sha256((source / path).read_bytes()).hexdigest()
        lines.append("\t".join((name, family, release.split(";")[0].replace("\t", " "), licence, text, str(len(b)), hashlib.sha256(b).hexdigest(),
                                xxhash.xxh64(b).hexdigest(), original, str(len(have)))))
        print(name, len(b), "bytes,", len(have), "characters")
    (OUT / "MANIFEST.tsv").write_text("\n".join(lines) + "\n")
    print("made with fontTools", version)
    return 0


if __name__ == "__main__":
    sys.exit(main())
