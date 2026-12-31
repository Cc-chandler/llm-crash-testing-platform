package com.webtest.crashlab;

import android.app.Activity;
import android.os.Bundle;
import android.util.TypedValue;
import android.view.View;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.TextView;

/**
 * CrashLab：用于验证自动化测试平台崩溃捕获能力的演示应用。
 * 两个按钮分别触发 NullPointerException 与 ArrayIndexOutOfBoundsException，
 * 第三个按钮正常动作（用于让随机探索有安全的控件可点）。
 */
public class MainActivity extends Activity {
    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        int pad = (int) TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_DIP, 20,
                getResources().getDisplayMetrics());
        root.setPadding(pad, pad * 2, pad, pad);

        TextView title = new TextView(this);
        title.setText("CrashLab 演示应用\n用于验证测试平台的崩溃捕获");
        title.setTextSize(19);
        root.addView(title);

        Button ok = new Button(this);
        ok.setText("正常操作");
        ok.setOnClickListener(new View.OnClickListener() {
            public void onClick(View v) {
                ((Button) v).setText("已点击 #" + (System.currentTimeMillis() / 1000));
            }
        });
        root.addView(ok);

        Button npe = new Button(this);
        npe.setText("触发空指针");
        npe.setOnClickListener(new View.OnClickListener() {
            public void onClick(View v) {
                String s = null;
                s.length(); // 故意：必然抛 NullPointerException
            }
        });
        root.addView(npe);

        Button oob = new Button(this);
        oob.setText("触发数组越界");
        oob.setOnClickListener(new View.OnClickListener() {
            public void onClick(View v) {
                int[] a = new int[3];
                a[10] = 1; // 故意：必然抛 ArrayIndexOutOfBoundsException
            }
        });
        root.addView(oob);

        setContentView(root);
    }
}
