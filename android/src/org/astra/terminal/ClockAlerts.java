package org.astra.terminal;

import android.app.*;
import android.content.*;
import android.content.pm.PackageManager;
import android.media.AudioAttributes;
import android.media.RingtoneManager;
import android.net.Uri;
import android.os.Build;
import android.os.SystemClock;
import android.provider.Settings;
import org.json.*;
import java.util.*;

/** Local OS alarms only. No service, microphone, network request or media-volume setter. */
public final class ClockAlerts extends BroadcastReceiver {
    private static boolean firstSync=true;
    private static String lastFailure="";
    private static String firedKey(JSONObject e){return "last-fired:"+e.optString("kind")+":"+e.optString("id");}
    private static final String PREF="astra.clock.alerts", CHANNEL="astra_clock_alerts";
    private static android.content.SharedPreferences prefs(Context c){return c.getSharedPreferences(PREF,Context.MODE_PRIVATE);}
    private static PendingIntent intent(Context c,String uid){
        Intent i=new Intent(c,ClockAlerts.class).setAction("org.astra.terminal.CLOCK_DUE")
            .setData(Uri.parse("astra-clock://due/"+Uri.encode(uid))).putExtra("uid",uid);
        return PendingIntent.getBroadcast(c,0,i,PendingIntent.FLAG_UPDATE_CURRENT|PendingIntent.FLAG_IMMUTABLE);
    }
    private static boolean exact(Context c){AlarmManager a=c.getSystemService(AlarmManager.class);return Build.VERSION.SDK_INT<31||a.canScheduleExactAlarms();}
    public static String status(Context c){
        NotificationManager n=c.getSystemService(NotificationManager.class);
        return (exact(c)?"Exact OS scheduling available":"Exact alarm access not granted; background alerts may be delayed")
            + (n.areNotificationsEnabled()?" · Notifications enabled":" · Notifications blocked")
            + (lastFailure.isEmpty()?"":" · Scheduling error: "+lastFailure) + ". Force-stop, power-off and manufacturer restrictions can prevent alerts. Core connection is required to edit schedules.";
    }
    public static void permissions(Context c){
        if(!(c instanceof Activity))return;
        Activity a=(Activity)c;
        a.runOnUiThread(()->{
            if(Build.VERSION.SDK_INT>=33&&a.checkSelfPermission("android.permission.POST_NOTIFICATIONS")!=PackageManager.PERMISSION_GRANTED){
                a.requestPermissions(new String[]{"android.permission.POST_NOTIFICATIONS"},7302);return;
            }
            if(Build.VERSION.SDK_INT>=31&&!exact(a))a.startActivity(new Intent(Settings.ACTION_REQUEST_SCHEDULE_EXACT_ALARM,Uri.parse("package:"+a.getPackageName())));
            else a.startActivity(new Intent(Settings.ACTION_APP_NOTIFICATION_SETTINGS).putExtra(Settings.EXTRA_APP_PACKAGE,a.getPackageName()));
        });
    }
    private static JSONArray array(Context c){try{return new JSONArray(prefs(c).getString("events","[]"));}catch(Exception e){return new JSONArray();}}
    public static synchronized void sync(Context c,String source){
        try{
            JSONObject data=new JSONObject(source);android.content.SharedPreferences p=prefs(c);
            String terminal=data.optString("terminal");boolean enabled=data.optBoolean("enabled",true);
            boolean changed=!terminal.equals(p.getString("terminal",terminal));
            JSONArray old=array(c), next=data.has("server_time")?data.optJSONArray("events"):old;
            if(next==null||changed||terminal.isEmpty())next=new JSONArray();
            p.edit().putString("terminal",terminal).putBoolean("priority",data.optBoolean("priority",true)).putBoolean("enabled",enabled).apply();
            Set<String> ids=new HashSet<>();for(int i=0;i<next.length();i++)ids.add(next.getJSONObject(i).getString("uid"));
            AlarmManager am=c.getSystemService(AlarmManager.class);NotificationManager nm=c.getSystemService(NotificationManager.class);
            for(int i=0;i<old.length();i++){String uid=old.getJSONObject(i).getString("uid");if(!enabled||!ids.contains(uid)){am.cancel(intent(c,uid));nm.cancel(uid,0);}}
            JSONArray normalized=new JSONArray();
            for(int i=0;i<next.length();i++){
                JSONObject e=next.getJSONObject(i);String uid=e.getString("uid");
                long deviceDue=(long)((e.getDouble("due")-data.optDouble("offset",0))*1000);
                e.put("deviceDue",deviceDue);
                JSONObject previous=null;for(int j=0;j<old.length();j++)if(old.getJSONObject(j).getString("uid").equals(uid))previous=old.getJSONObject(j);
                if(e.getString("kind").equals("timer"))e.put("elapsedDue",previous!=null?previous.optLong("elapsedDue",SystemClock.elapsedRealtime()+deviceDue-System.currentTimeMillis()):SystemClock.elapsedRealtime()+deviceDue-System.currentTimeMillis());
                normalized.put(e);
            }
            p.edit().putString("events",normalized.toString()).commit();
            if(enabled)for(int i=0;i<normalized.length();i++){
                JSONObject event=normalized.getJSONObject(i), previous=null;
                for(int j=0;j<old.length();j++)if(old.getJSONObject(j).getString("uid").equals(event.getString("uid")))previous=old.getJSONObject(j);
                if(firstSync||previous==null||Math.abs(previous.optLong("deviceDue")-event.optLong("deviceDue"))>1000||event.optLong("deviceDue")<=System.currentTimeMillis())schedule(c,event,false);
            }
            firstSync=false;lastFailure="";
        }catch(Exception error){lastFailure=error.getClass().getSimpleName();} // Never weaken scheduling permissions.
    }
    private static void schedule(Context c,JSONObject e,boolean reboot)throws Exception{
        String uid=e.getString("uid");if(prefs(c).contains("fired:"+uid)||prefs(c).getLong(firedKey(e),0)>=(long)(e.getDouble("due")*1000))return;
        boolean timer=e.getString("kind").equals("timer");
        long due=timer?(reboot?SystemClock.elapsedRealtime()+e.getLong("deviceDue")-System.currentTimeMillis():e.getLong("elapsedDue")):e.getLong("deviceDue");
        if(timer&&reboot)e.put("elapsedDue",due);
        long now=timer?SystemClock.elapsedRealtime():System.currentTimeMillis();
        if(due<=now){deliver(c,e);return;}
        AlarmManager am=c.getSystemService(AlarmManager.class);int type=timer?AlarmManager.ELAPSED_REALTIME_WAKEUP:AlarmManager.RTC_WAKEUP;
        if(exact(c))am.setExactAndAllowWhileIdle(type,due,intent(c,uid));else am.setAndAllowWhileIdle(type,due,intent(c,uid));
    }
    private static void deliver(Context c,JSONObject e)throws Exception{
        android.content.SharedPreferences p=prefs(c);String uid=e.getString("uid");
        if(!p.getBoolean("enabled",true)||p.getBoolean("priority",true)||p.contains("fired:"+uid)||p.getLong(firedKey(e),0)>=(long)(e.getDouble("due")*1000))return;
        NotificationManager nm=c.getSystemService(NotificationManager.class);
        if(!nm.areNotificationsEnabled())return;
        AudioAttributes audio=new AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_ALARM).setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION).build();
        NotificationChannel channel=new NotificationChannel(CHANNEL,"Clock timers and alarms",NotificationManager.IMPORTANCE_HIGH);
        channel.setSound(RingtoneManager.getDefaultUri(RingtoneManager.TYPE_ALARM),audio);nm.createNotificationChannel(channel);
        Intent open=c.getPackageManager().getLaunchIntentForPackage(c.getPackageName());
        PendingIntent content=PendingIntent.getActivity(c,0,open,PendingIntent.FLAG_UPDATE_CURRENT|PendingIntent.FLAG_IMMUTABLE);
        Notification notification=new Notification.Builder(c,CHANNEL).setSmallIcon(android.R.drawable.ic_lock_idle_alarm)
            .setContentTitle(e.getString("kind").equals("timer")?"ASTRA timer complete":"ASTRA alarm")
            .setContentText(e.optString("label","Clock alert")).setContentIntent(content).setAutoCancel(true)
            .setTimeoutAfter(3600000).setCategory(Notification.CATEGORY_ALARM).setVisibility(Notification.VISIBILITY_PRIVATE).setOnlyAlertOnce(true).build();
        // Receipt is persisted before delivery: a restart can never replay an audible alert.
        p.edit().putLong("fired:"+uid,System.currentTimeMillis()).putLong(firedKey(e),(long)(e.getDouble("due")*1000)).commit();nm.notify(uid,0,notification);
        List<Map.Entry<String,?>> entries=new ArrayList<>(p.getAll().entrySet());
        Set<String> retained=new HashSet<>();JSONArray current=array(c);for(int i=0;i<current.length();i++)retained.add("fired:"+current.getJSONObject(i).getString("uid"));
        entries.removeIf(item->!item.getKey().startsWith("fired:")||retained.contains(item.getKey()));
        if(entries.size()>512){entries.sort(Comparator.comparingLong(item->((Number)item.getValue()).longValue()));android.content.SharedPreferences.Editor edit=p.edit();for(int i=0;i<entries.size()-512;i++)edit.remove(entries.get(i).getKey());edit.apply();}
    }
    private static JSONObject recurring(JSONObject event)throws Exception{
        JSONArray days=event.optJSONArray("days");if(days==null||days.length()==0)return null;
        TimeZone zone=TimeZone.getTimeZone(event.optString("timezone","UTC"));
        Calendar now=Calendar.getInstance(zone);
        for(int d=0;d<9;d++){
            Calendar next=(Calendar)now.clone();next.add(Calendar.DAY_OF_YEAR,d);
            next.set(Calendar.HOUR_OF_DAY,event.getInt("hour"));next.set(Calendar.MINUTE,event.getInt("minute"));next.set(Calendar.SECOND,0);next.set(Calendar.MILLISECOND,0);
            int weekday=(next.get(Calendar.DAY_OF_WEEK)+5)%7;boolean match=false;for(int j=0;j<days.length();j++)match|=days.getInt(j)==weekday;
            if(match&&next.getTimeInMillis()>System.currentTimeMillis()){
                JSONObject result=new JSONObject(event.toString());long due=next.getTimeInMillis();result.put("due",due/1000.0);result.put("deviceDue",due);
                result.put("uid","alarm:"+event.getString("id")+":"+due);return result;
            }
        }return null;
    }
    @Override public void onReceive(Context context,Intent intent){
        synchronized(ClockAlerts.class){try{
            JSONArray entries=array(context);boolean reboot=Intent.ACTION_BOOT_COMPLETED.equals(intent.getAction());
            if(!"org.astra.terminal.CLOCK_DUE".equals(intent.getAction())){
                Map<String,JSONObject> restored=new LinkedHashMap<>();
                for(int i=0;i<entries.length();i++){
                    JSONObject event=entries.getJSONObject(i);restored.put(event.getString("uid"),event);schedule(context,event,reboot);
                    if(event.optLong("deviceDue")<=System.currentTimeMillis()){
                        JSONObject next=recurring(event);if(next!=null){restored.put(next.getString("uid"),next);schedule(context,next,false);}
                    }
                }
                JSONArray result=new JSONArray();for(JSONObject event:restored.values())result.put(event);
                prefs(context).edit().putString("events",result.toString()).apply();return;
            }
            String uid=intent.getStringExtra("uid");JSONArray updated=new JSONArray();
            for(int i=0;i<entries.length();i++){
                JSONObject entry=entries.getJSONObject(i);updated.put(entry);
                if(entry.getString("uid").equals(uid)){
                    deliver(context,entry);JSONObject next=recurring(entry);if(next!=null){updated.put(next);schedule(context,next,false);}
                }
            }
            prefs(context).edit().putString("events",updated.toString()).apply();
        }catch(Exception ignored){}}
    }
}
