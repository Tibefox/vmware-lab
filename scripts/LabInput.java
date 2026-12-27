// Compile using the guest JDK. Execute only after confirming the foreground window.
import java.awt.Robot;
import java.awt.event.InputEvent;
import java.awt.GraphicsEnvironment;
import java.awt.Toolkit;
import java.awt.Dimension;

public class LabInput {
    static int num(String s,int hi) {
        int n=Integer.parseInt(s);
        if(n<0 || n>hi) throw new IllegalArgumentException("Out of range");
        return n;
    }
    public static void main(String[] args) throws Exception {
        if(args.length==1 && "--help".equals(args[0])) {
            System.out.println("m:x,y  left  right  k:keycode[,keycode]  w:ms (max 5000)");
            return;
        }
        if(GraphicsEnvironment.isHeadless() || args.length==0 || args.length>12)
            throw new IllegalArgumentException("Use 1-12 actions on a visible desktop");
        Dimension size=Toolkit.getDefaultToolkit().getScreenSize();
        Robot r=new Robot();
        r.setAutoDelay(75);
        for(int i=0;i<args.length;i++) {
            String a=args[i];
            if(a.startsWith("w:")) r.delay(num(a.substring(2),5000));
            else if(a.startsWith("m:")) {
                String[] xy=a.substring(2).split(",");
                r.mouseMove(num(xy[0],size.width-1),num(xy[1],size.height-1));
            } else if(a.equals("left") || a.equals("right")) {
                int b=a.equals("left")?InputEvent.BUTTON1_MASK:InputEvent.BUTTON3_MASK;
                try { r.mousePress(b); } finally { r.mouseRelease(b); }
            } else if(a.startsWith("k:")) {
                String[] keys=a.substring(2).split(",");
                int j=0;
                try { for(;j<keys.length;j++)r.keyPress(num(keys[j],65535)); }
                finally { while(j>0)r.keyRelease(num(keys[--j],65535)); }
            } else throw new IllegalArgumentException("Unknown action");
        }
    }
}
