PROGRAM bombeo
  VAR
    presion_campo AT %IW100 : INT;
    pb_marcha AT %IW101 : INT;
    pb_paro AT %IW102 : INT;
    pb_rearme AT %IW103 : INT;
    bomba AT %QX100.0 : BOOL;
    baliza AT %QX100.1 : BOOL;
    hr_presion AT %QW0 : INT;
    hr_marcha AT %QW1 : INT;
    hr_orden AT %QW4 : INT;
    hr_alarma AT %QW5 : INT;
  END_VAR
  VAR
    orden : BOOL := FALSE;
    alarma : BOOL := FALSE;
    ant_marcha : BOOL := FALSE;
    ant_paro : BOOL := FALSE;
    orden_pub : INT := 0;
  END_VAR

  (* EB-01, nivel 1. Misma logica que el Controllino del diseno anterior.
     Disparo si presion > 818 (8,0 bar): para la bomba y enclava la alarma.
     Rearme solo con pulsador de rearme Y presion < 716 (7,0 bar).
     La proteccion manda sobre cualquier orden, local o de red. *)

  (* Orden por red: un cliente escribio HR4 con FC6 *)
  IF hr_orden <> orden_pub THEN
    IF hr_orden = 1 AND NOT alarma THEN
      orden := TRUE;
    ELSIF hr_orden = 0 THEN
      orden := FALSE;
    END_IF;
  END_IF;

  (* Pulsadores de campo, por flanco de subida *)
  IF (pb_marcha <> 0) AND NOT ant_marcha THEN
    orden := TRUE;
  END_IF;
  IF (pb_paro <> 0) AND NOT ant_paro THEN
    orden := FALSE;
  END_IF;
  ant_marcha := pb_marcha <> 0;
  ant_paro := pb_paro <> 0;

  (* Proteccion *)
  IF presion_campo > 818 THEN
    alarma := TRUE;
  END_IF;
  IF alarma AND (pb_rearme <> 0) AND (presion_campo < 716) THEN
    alarma := FALSE;
  END_IF;
  IF alarma THEN
    orden := FALSE;
  END_IF;

  (* Salidas de campo *)
  bomba := orden;
  baliza := alarma;

  (* Contrato hacia arriba (esclavo 502, HR base 0) *)
  hr_presion := presion_campo;
  IF bomba THEN
    hr_marcha := 1;
  ELSE
    hr_marcha := 0;
  END_IF;
  IF orden THEN
    orden_pub := 1;
  ELSE
    orden_pub := 0;
  END_IF;
  hr_orden := orden_pub;
  IF alarma THEN
    hr_alarma := 1;
  ELSE
    hr_alarma := 0;
  END_IF;
END_PROGRAM

CONFIGURATION Config0
  RESOURCE Res0 ON PLC
    TASK task0(INTERVAL := T#100ms, PRIORITY := 0);
    PROGRAM instance0 WITH task0 : bombeo;
  END_RESOURCE
END_CONFIGURATION
