package org.astra.terminal;

import android.app.Activity;
import android.content.Intent;
import android.content.SharedPreferences;
import android.os.SystemClock;
import android.provider.Settings;
import android.widget.Button;
import android.widget.LinearLayout;

/** Optional Home entry for a provisioned tablet. Qt still starts through its normal activity. */
public final class ApplianceHome extends Activity {
    @Override
    protected void onResume() {
        super.onResume();

        SharedPreferences state = getSharedPreferences("appliance-home", MODE_PRIVATE);
        long now = SystemClock.elapsedRealtime();
        long last = state.getLong("last-launch", -1);
        if (last >= 0 && now >= last && now - last < 4000) {
            showMaintenance();
            return;
        }
        openAstra(state, now);
    }

    private void openAstra(SharedPreferences state, long now) {
        state.edit().putLong("last-launch", now).commit();
        Intent intent = new Intent(Intent.ACTION_MAIN);
        intent.setClassName(getPackageName(), "org.qtproject.qt.android.bindings.QtActivity");
        intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TOP | Intent.FLAG_ACTIVITY_SINGLE_TOP);
        startActivity(intent);
    }

    private void showMaintenance() {
        LinearLayout panel = new LinearLayout(this);
        panel.setOrientation(LinearLayout.VERTICAL);
        Button open = new Button(this);
        open.setText("Open ASTRA");
        open.setOnClickListener(view ->
            openAstra(getSharedPreferences("appliance-home", MODE_PRIVATE), SystemClock.elapsedRealtime()));
        panel.addView(open);
        Button settings = new Button(this);
        settings.setText("Android settings");
        settings.setOnClickListener(view -> startActivity(new Intent(Settings.ACTION_SETTINGS)));
        panel.addView(settings);
        setContentView(panel);
    }
}
