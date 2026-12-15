# Product cover

仅 `product` 模式读取。商品图生成为一张 16:9，连续裁切见 [封面主入口](../SKILL.md)。

## Pre-generation design (先看参考图，再定视觉方案)

动笔填提示词前，必须先实际查看实物参考图，并围绕**“高点击率视频封面图（缩略图一眼抓人）”**这一目标，敲定以下 4 项具体设计（严禁直接套用空泛描述）：

1. **商品占绝对主体，按商品特点定最抓眼景别（第一铁律）**：无论采用何种构图，商品本体都必须是画面的绝对视觉中心，占据画面最大视觉权重（建议占画面主体面积约 **60%–75%**），纵向充分撑满画幅、一眼抓住观众注意力。
   - **根据手办/商品自身特点决定取景，不搞“一刀切”**：
     - 若手办核心亮点集中在**表情、脸部涂装、上半身服饰与手部动作**（或身形修长，拍全身会让脸部在缩略图里过小），优先采用**半身特写或腰部以上中近景**，主动裁去非核心下半段，把面部与标志性细节推大到极致；
     - 若手办的标志性卖点在于**全身动态、坐姿/跃起姿态、腿部线条、拖尾大裙摆或华丽场景底座**（或商品本身是宽扁整体，如键盘、礼盒、整机数码），则**不要硬截下半身**，采用**三分之二身、斜角近景或饱满的全身构图**完整呈现核心造型，但同样必须推近镜头让主体撑满画幅，绝不拍小拍远。
   - **头脸与核心卖点零裁切**：帽顶、头部、面部与最核心卖点必须完整留在画面内、不被画幅边缘切掉也不被文字遮挡。
2. **图文紧凑咬合，拒绝“PPT 左右大留白”**：
   - 不要把商品孤零零缩在最右侧、左侧留出一大片空洞背景。将文字块与商品主体紧凑组织在画面视觉核心区（方便后续 4:3 裁切也能完整保留图文），**鼓励文字边缘、装饰飘带与商品的非面部延伸部分（如飘逸裙摆、披风、武器、外轮廓光）形成自然的前后景呼应或轻度穿插**，让画面成为一套浑然一体的商业封面，而不是“左边贴字、右边贴图”的割裂排版。
3. **纯净浅景深背景与动感氛围**：根据参考图的 IP 气质、商品品类与主色调，设计**干净通透、带大光圈浅景深虚化**的纯化背景与 1–2 种带轻微动态模糊/柔焦的氛围点缀（禁止只写“纯色/渐变”，也**不要在背景底部硬塞死板的地平线、地面或贴纸般清晰的杂物**，把全部锐度留给商品与文字）：
   - 奇幻/二次元手办：如“微仰视澄澈蓝天与柔焦白云，点缀带轻微动态模糊的微风气流线与零星飘落白羽”
   - 数码/机甲/潮玩：如“深灰蓝金属光影暗调虚化背景，搭配柔和冷色轮廓光与浅景深微光粒子”
   - 萌系/毛绒/食品/日用：如“温暖奶油色柔焦光斑背景，搭配柔和逆光晕染”
4. **精细设计有动感的封面艺术字（防丑、防呆板硬规则）**：**禁止使用“好看的艺术字”“炫酷字体”等空泛词，也避免生成僵直呆板的普通印刷体或笨重的实心色块按钮框**。必须在提示词中把以下 4 个维度全部写具体：
   - **有气韵的字体风格**：匹配商品气质且强调设计感与微动感——二次元/优雅/奇幻/古风用“略带右倾与优雅收锋笔触的动感衬线艺术字 / 飘逸书法艺术体”；数码/机甲/硬核用“凌厉切角粗黑体 / 力量感斜体”；可爱/毛绒/零食/日用用“圆润饱满手绘 POP 体”。
   - **主标题色彩、工艺与托底装饰**：明确写出主色/柔和渐变色（如“暖象牙白微渐变浅米金”）、深色立体厚描边与投影，必要时在主标题下方加入一条**流线型弧形飘带或装饰细线**增强整体设计感与视觉引导。
   - **轻盈通透的副标题展示形式（有副标题时必写）**：优先采用**半透明深色/同色系底托 + 纤细流线型/几何花纹描边框（四角星芒或细线收口）**，避免厚重死板的实心矩形牌或游戏 UI 按钮感；副标题字号要舒展饱满，框内字体写明颜色与微发光质感。
   - **呼应主题的小装饰**：在文字与边框交界处点缀极少量贴合 IP 调性的精致微元素（如细小四角星光、流光线条），克制不杂乱。

## Composition and type

- Product covers must use a real product photo as the reference — never substitute anime or character illustration. Keep facial features, body proportions, main outfit structure, and key accessories; pixel-perfect replication is not required, and slight differences in folds or silhouette are acceptable.
- **Match framing to the product's visual highlight — never crop blindly.** Choose half-body / waist-up close-ups when a figurine's main draw is its face, expression, and upper-body details (or when full height would make the face too small at thumbnail scale); choose three-quarter or tight full-body framing when the signature appeal is the full pose, sitting/leaping silhouette, leg/skirt flow, or diorama base. Either way, keep the subject large, close, and filling the 16:9 frame with no empty margins.
- **Cohesive, tight framing.** Keep the product and title tightly integrated (roughly 60%–75% product dominance, light visual interplay between text flourishes and non-facial product edges like robe hems or wands), avoiding hollow empty voids between text and subject.
- Model paints all type (font style, tilt/brushwork, gradient/fill, stroke, shadow, swoosh/underline flourish, light translucent subtitle frame, micro-decorations, layout) in the same call.
- Confirmed copy only, and **keep it short**: main title **4–8 chars**, optional subtitle **4–8 chars**, both lines together **at most 14**. Short copy buys huge type size and instant readability at thumbnail scale — cut words rather than shrink the glyphs.
- Pure, shallow-depth-of-field thematic background with motion-softened atmosphere so 100% of sharpness stays on the product and typography.

## Do not

- Do not add/fix/replace type afterward (FFmpeg, PIL, Photoshop, Canva, …). Crop/resize of the generated pixels is allowed.
- Do not write vague typography/background descriptions (e.g. "好看的艺术字", "干净纯色背景") — always specify concrete font style/energy, colors, stroke/shadow, translucent subtitle framing, and shallow-DOF thematic backdrop derived from the reference photo.
- Do not rigidly crop off the lower body of every figurine regardless of pose, and do not pull the camera far back just to show empty space or an unimportant base at the expense of making the subject look small.
- Do not leave huge hollow background gaps between the title and the product, and do not use clunky solid-block UI buttons for subtitles.
- Do not let the title or background overpower or shrink the product; never cover the product's head, face, or signature details. Do not add empty margins around the composition.
- Do not compose in a way that clearly changes the product's identity or version; judge product consistency by the human-eye tolerance above.
- Do not paint 云逛、口播、混剪、资讯、宣传片、广告、配方、提示词、BGM、字幕、封面 onto the image (see [广告对外文本禁词](../../../SKILL.md#对外文本禁词硬性)). The **generation prompt may use 封面**.
- Do not deliver a watermark, logo, extra sentence, English, or a deformed unrecognizable product.

## Redo only if

**How to check.** Side-by-side against the product reference photo: inspect **`cover.jpg`**, then **`cover-4x3.jpg`** at the already-verified continuous crop center. Confirm the product clearly dominates the frame at a strong, clickable scale suited to its signature pose/details, matches the reference's facial features, overall proportions, main outfit/body structure, and key accessories, and that the artistic title looks cohesive, designed, and readable in both 16:9 and 4:3. Slight differences in folds or silhouette are fine.

**Do not redo for.** The 4:3 is a secondary placement. Acceptable without a redo:

- Title glyphs slightly clipped by the 4:3 left/right edge while still readable
- Natural light overlap between title flourishes/edges and non-facial product parts (wand, robe hem, sleeve)
- A stroke or glow crossing the 4:3 edge
- Minor stroke or layout imperfections when the typography still looks cohesive and designed
- Slight fold or silhouette differences vs the reference

**Redo only when** any of these is true:

- No image, or canvas is not 16:9 enough for `crop_cover43.py` (script exits)
- Product is framed too far away / too small, or fails to dominate the frame as the clear visual hero
- Body proportions are badly wrong, or overall proportions do not match the product
- Main outfit/product structure is wrong, or a key accessory is missing / misshapen
- Face does not match the product
- Head or face is cut by the canvas edge, or completely hidden
- Typography is severely garbled, unreadable, missing, clearly a different phrase than the confirmed copy, or degrades into unstyled/low-contrast plain text that hurts thumbnail appeal
- 4:3 crop loses the product itself or loses readable title text

**Retry policy.** At most 3 redos total using the active generation method (built-in image generation tool by default, or the user-specified method if no built-in tool is available), keeping the same product reference photo. No hit → pass. If no image can be generated (missing built-in tool and no user-specified method, tool/API error, refusal, or still failing after the retry limit) → immediately stop the cover flow and report the exact failure reason to the user.

## Prompt template

Fill every placeholder based on visual inspection of the physical product reference image. Deliver the filled prompt, not this blank template.

```text
高点击率视频网站商品封面设计，16:9宽屏构图（1920×1080，不要生成 4:3、方形或竖图）。

主体与构图：严格基于提供的实物商品参考图，将<商品名称与核心形态>作为画面的绝对视觉主体，放置在<画面偏右 / 偏左核心区>，占据画面主要视觉面积（约 65%–75%），纵向充分撑满画幅、冲击力极强。根据该商品最突出的视觉卖点，采用<最能放大魅力的景别与机位，如：侧重脸部与上半身细节时用微仰视半身/腰部以上中近景特写；侧重整体跃起/坐姿动态、大裙摆或场景底座时用三分之二身或饱满全身近景>，完整保留参考图的脸部特征、头身比例、主要造型/服装结构与关键配件（衣褶与动态感可自然适配，不要更换款式或增减关键配件）；帽顶/头部、面部与核心卖点完整留在画面内不被裁切或遮挡，表面呈现精致商业摄影级的<对应材质质感，如PVC漆面高光、柔润肤色与立体阴影 / 金属拉丝冷光>，主体轮廓与镜头前伸部位富有空间纵深感。

背景与氛围：采用大光圈浅景深虚化的纯净<根据参考图配色与气质定制的具体场景，如微仰视澄澈蓝天与柔焦白云 / 深邃冷调金属光影虚化>，不要出现死板的地平线或杂乱地面；点缀少量带轻微动态模糊的<呼应主题的氛围元素，如微风气流丝带与零星飘落白羽 / 柔焦光斑>，把全部锐度集中在商品主体与文字上。

封面文字与艺术字排版：在<画面偏左 / 偏右区域>紧凑排布极具商业设计感的中文艺术字（与商品主体紧密呼应，不要留出大片空洞背景；文字边缘可与商品非面部延伸部位自然形成轻度前后景穿插，绝不遮挡头部与面部；仅出现以下文字，逐字准确，由模型一次绘制完成，严禁额外文字或英文）：
- 主标题：“<主标题，4–8字>”，采用<带设计感与轻微动感/笔触收锋的具体字体，如略带右倾与飘逸笔锋的优雅衬线艺术字 / 凌厉切角粗黑体>，填充<具体主色或柔和渐变，如暖象牙白微渐变浅米金>，搭配<深色立体厚描边与柔和投影>，下方配一条<呼应气质的优雅弧形飘带或装饰细线>托底，字号硕大饱满、缩略图下锐利醒目；
- 副标题（可选，无则删去本行）：紧贴主标题下方，采用<轻盈通透的展示容器，如半透明深蓝底托配纤细银白流线型花纹边框与四角星芒收口，避免笨重实心按钮感>，框内写有舒展大号的<具体字色与微发光质感，如亮银白至冰蓝微发光字体>“<副标题，4–8字>”。

整体风格：高对比度商业产品封面摄影质感，色彩明快通透、面部与材质细腻锐利，画面饱满无四周空边；无水印、无 Logo、无英文、无乱码、无多余句子、无畸形主体。
```

### Filled example (带实物参考图时的填写示范)

> 注意：正常流程会同时传入商品实物参考图，重点把笔墨放在**按角色特点定最抓眼景别（本例亮点在面部与迎风上半身，故选用半身中近景特写）、图文紧凑呼应、浅景深纯化背景与动感艺术字设计**上：

```text
高点击率视频网站商品封面设计，16:9宽屏构图（1920×1080）。

主体与构图：严格基于提供的实物商品参考图，将《魔女之旅》伊蕾娜 bloom Ver. 1/7 比例 PVC 动漫手办作为画面的绝对视觉主体，放置在画面偏右核心区，占据画面主要视觉面积（约 70%），帽顶接近画幅上缘、迎风扬起的宽大裙摆与伸展的左手向外张开充满动感。采用微仰视半身中近景特写，果断裁去腿部与底座等下半段，将人物上半身、精致面容、宽檐魔女帽与迎风披风大幅推近到镜头前；完整保留参考图的灰白色飘逸长发、蓝紫色大眼与甜美微笑、黑色蓝里尖顶魔女帽（浅棕菱格帽带与金色吊坠）、红披肩内衬、白衬衫绿蝴蝶结、左胸金蓝徽章、黑色金边法袍、银灰菱格纹蓝里裙摆、右手木质魔杖与左手自然张开姿势；头部与面部通透明亮、完整无遮挡，呈现细腻商业摄影级 PVC 漆面光泽与饱满明暗对比。

背景与氛围：采用大光圈浅景深虚化的微仰视澄澈蓝天与蓬松柔焦白云，不出现海平线或地面；画面点缀少量带轻微动态模糊的微风气流丝带与零星飘落白羽，烘托迎风起飞的轻盈空气感，全部视觉锐度聚焦在手办主体与文字上。

封面文字与艺术字排版：在画面偏左区域紧凑排布极具商业设计感的中文艺术字（与人物紧密呼应，不留大片空洞留白；文字末尾与裙摆、魔杖自然形成轻度前后景呼应，绝不遮挡人物头脸；仅出现以下文字，逐字准确，由模型一次绘制完成）：
- 主标题：“灰之魔女”，采用略带右倾、笔画富有飘逸收锋与优雅气韵的动感衬线艺术字，暖象牙白微渐变浅米金填充，配深海蓝色立体厚描边与柔和投影，下方带一条优雅舒展的金色弧形流线飘带托底，字号硕大醒目；
- 副标题：紧贴主标题下方，采用轻盈通透的半透明深蓝底托配纤细银白流线型花纹边框与四角星芒收口，框内写有舒展大号的亮白微发光字体“伊蕾娜手办”。

整体风格：高对比度商业模玩封面摄影质感，色彩明快通透、高画质、画面饱满无四周空边；无水印、无 Logo、无英文、无乱码、无多余句子、无畸形主体。
```

## Delivery

Besides the two covers, deliver the filled prompt that was actually used — not this blank template.
