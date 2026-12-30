"""Build the architecture figure using matplotlib."""
import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
from matplotlib.patches import FancyBboxPatch, Rectangle
from pathlib import Path
matplotlib.rcParams.update({'pdf.fonttype':42,'font.family':'DejaVu Sans'})
navy='#173149'; teal='#006c64'; orange='#993d1a'; grey='#435b68'
fig=plt.figure(figsize=(7.04,2.22))
ax=fig.add_axes([0,0,1,1]);ax.set(xlim=(0,704),ylim=(0,222));ax.axis('off')
def word(x,y,t,size=8,color=navy,b=False,ha='center'):
 ax.text(x,y,t,size=size,color=color,weight='bold' if b else 'normal',ha=ha,va='center')
def box(x,y,w,h,t,a,b=None,color=navy):
 ax.add_patch(FancyBboxPatch((x,y),w,h,boxstyle='round,pad=0,rounding_size=5',ec=color,fc='white',lw=.8))
 mid=x+w/2
 word(mid,y+h-15,t,8.5,color,True)
 word(mid,y+h-33,a,7.55)
 if b: word(mid,y+h-48,b,7.55)
def arrow(x1,y1,x2,y2,c=grey):
 ax.annotate('',xy=(x2,y2),xytext=(x1,y1),arrowprops=dict(arrowstyle='-|>',connectionstyle='arc3',shrinkA=0,shrinkB=0,lw=.88,color=c,mutation_scale=9))
for x,w,c,t,fg in [(0,414,'#eff4f7','JAVA SERVICE',navy),(439,265,'#ecf6f3','NATIVE LIBRARY',teal)]:
 ax.add_patch(Rectangle((x,29),w,193,fc=c,ec='none'))
 word(x+11,207,t,8,fg,True,'left')
ax.plot([426.5,426.5],[30,194],ls='--',lw=.7,c=grey)
word(426,207,'JNI',8,grey,True)
box(10,126,162,61,'Replacement request','NativeBudget takes a permit','before creating a candidate.',color=teal)
box(10,49,162,61,'Operation request','Caller supplies a version','and a message or ciphertext.')
box(200,126,201,61,'KeyRing.rotate','Prepare and publish a session.','Wait for old users, then close.',teal)
box(200,49,201,61,'KeyRing.with','Admit only the current version.','Release the user count on exit.')
box(453,126,239,61,'OpenSSL and registry','Generate a candidate and register it.','Release the old slot after the last lease.',teal)
box(453,49,239,61,'Handle lookup and operation','Check slot, generation and algorithm.','Lease the key for signing or decapsulation.')
for y,c in [(157,teal),(80,navy)]:
 arrow(172,y,200,y,c); arrow(401,y,453,y,c)
word(352,12,'A replacement permit covers the interval from candidate preparation through old-key closure.',8.1,teal,True)
fig.savefig(Path(__file__).resolve().parent/'figures'/'architecture.pdf')
