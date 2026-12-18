from plan import board,save
reviews=['港湾远景，暖光在左，灯塔在右侧，留足水面。','手背上亮，食指推红边餐巾船，船心亮，船底有投影。','外婆目光朝左，低镜框可露出眼睛，发髻和耳坠有侧光。','小女孩左侧，双发卡、金棕眼、针织领，目光朝右。','从同一外婆拍次接续眉眼变化，服装与光位不变。','右手从画面右缘伸入，弯曲三指与伸直食指可见，青边船在红边船右侧。','沿用女孩近景，双眼向右上回看，不改变窗格轴线。','外婆右，少女左，桌面在画幅下方，预留餐巾船的位置。','与片头同光色，海面及片名上方不加文字。']
for s,key,note in zip(board['shots'],['harbour','table','matron','child','matron','table','child','pair','harbour'],reviews):
 s.update(keys_ok=True,key_review=note)
 s['refs']['layout']=dict(file='inputs/'+key+'.png',use=note)
board['look'].update(model='外婆盘辫配细金镜架和珍珠耳坠，女孩琥珀眼、栗色短发和两枚金夹。',line='TV 赛璐璐的细彩线和分束发丝，眼睑上深下浅。')
save('drafts/board.json',board)
