"""Studio navigation metadata and read-only context summary; no GUI imports."""
VERSION='0.9.0'
PAGES=(('Chat','Research and conversation'),('Asset Studio','Rock asset worker'),('Nature Studio','Flower and mushroom generators'),('Scenes','Scene Composer'),('Knowledge','Local knowledge and feedback'),('Evaluation','Model benchmarks'),('Settings','Local runtime and preferences'))

def context_status(snapshot):
    if snapshot is None:
        return 'No chat request captured in this session. Context is only held in memory; no automatic export.'
    return (f"Model: {snapshot['model']} · Profile: {snapshot['profile']}\n"
            f"Requested window: {snapshot['context']:,} tokens · Generation budget: {snapshot['budget']:,} tokens\n"
            f"Knowledge: {snapshot['knowledge']}\n"
            f"System text: {len(snapshot['system']):,} characters (not a token count). Captured for the last submitted chat request; not proof of model processing. Excludes user/assistant history and image data.")

def nav_icon(name, color):
    """Original small line icons, rendered at 3x for sharp Windows DPI scaling."""
    from PIL import Image, ImageDraw
    image=Image.new('RGBA',(72,72)); d=ImageDraw.Draw(image)
    def line(points, width=1.6):d.line([(round(x*3),round(y*3)) for x,y in points],fill=color,width=round(width*3),joint='curve')
    def ellipse(box):d.ellipse(tuple(round(x*3) for x in box),outline=color,width=5)
    if name=='Chat':
        line([(5,4),(19,4),(21,7),(21,15),(18,17),(10,17),(5,21),(5,17),(3,15),(3,7),(5,4)])
        line([(7,9),(17,9)]);line([(7,13),(14,13)])
    elif name=='Asset Studio':
        line([(12,3),(21,8),(21,17),(12,22),(3,17),(3,8),(12,3)]);line([(3,8),(12,13),(21,8)]);line([(12,13),(12,22)])
    elif name=='Nature Studio':
        line([(12,21),(12,10),(16,6),(21,4),(20,9),(16,13),(12,14)]);line([(12,14),(7,13),(3,9),(3,5),(8,7),(12,11)]);line([(6,21),(18,21)])
    elif name=='Scenes':
        line([(12,3),(22,9),(12,15),(2,9),(12,3)]);line([(2,13),(12,19),(22,13)]);line([(2,17),(12,23),(22,17)])
    elif name=='Knowledge':
        ellipse((4,3,20,10));line([(4,7),(4,18),(7,21),(17,21),(20,18),(20,7)]);line([(4,13),(7,16),(17,16),(20,13)])
    elif name=='Evaluation':
        line([(9,3),(15,3)]);line([(10,3),(10,10),(4,19),(5,21),(19,21),(20,19),(14,10),(14,3)]);line([(7,16),(17,16)])
    elif name=='Settings':
        ellipse((8,8,16,16));line([(12,2),(12,5),(16,6),(18,4),(20,6),(18,9),(19,12),(22,12),(22,15),(19,15),(17,18),(18,20),(15,22),(13,19),(10,19),(8,22),(5,20),(6,17),(4,15),(2,15),(2,12),(5,12),(6,9),(4,6),(6,4),(9,6),(12,5)])
    else:raise ValueError('Unknown workspace icon: '+name)
    return image
