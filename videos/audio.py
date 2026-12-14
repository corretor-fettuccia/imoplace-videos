"""Mistura música + narração: a música baixa para 20% enquanto a voz fala."""

import subprocess


def mixar(video_mudo, saida, total, narracao=None, narr_inicio=1.0, narr_dur=0.0, musica=None):
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", video_mudo]
    filtros, entradas = [], 1
    fim_voz = narr_inicio + narr_dur

    if narracao:
        cmd += ["-i", narracao]
        idx_voz = entradas
        entradas += 1
        atraso = int(narr_inicio * 1000)
        filtros.append(f"[{idx_voz}:a]adelay={atraso}:all=1,volume=1.3,apad[voz]")

    if musica:
        cmd += ["-stream_loop", "-1", "-i", str(musica)]
        idx_mus = entradas
        entradas += 1
        if narracao:
            a, b, c, d = narr_inicio - 0.3, narr_inicio, fim_voz, fim_voz + 0.6
            envelope = (f"if(lt(t,{a:.2f}),1,if(lt(t,{b:.2f}),1-(t-{a:.2f})/0.3*0.8,"
                        f"if(lt(t,{c:.2f}),0.2,if(lt(t,{d:.2f}),0.2+(t-{c:.2f})/0.6*0.8,1))))")
        else:
            envelope = "1"
        filtros.append(
            f"[{idx_mus}:a]atrim=0:{total:.2f},asetpts=N/SR/TB,volume=0.6,"
            f"volume='{envelope}':eval=frame,afade=t=out:st={max(total - 1.0, 0):.2f}:d=1[mus]"
        )

    if narracao and musica:
        filtros.append("[mus][voz]amix=inputs=2:normalize=0:duration=first[a]")
    elif narracao:
        filtros.append("[voz]anull[a]")
    elif musica:
        filtros.append("[mus]anull[a]")
    else:
        filtros.append(f"anullsrc=r=44100:cl=stereo,atrim=0:{total:.2f}[a]")

    cmd += ["-filter_complex", ";".join(filtros), "-map", "0:v", "-map", "[a]",
            "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-t", f"{total:.2f}",
            "-movflags", "+faststart", saida]
    subprocess.run(cmd, check=True)


def juntar_vozes(primeira, segunda, atraso, saida):
    """5.2.0: uma trilha de voz só, com a 2ª narração começando `atraso` segundos depois da 1ª.

    Assim a música continua baixando uma vez para as duas falas (mixar não muda)."""
    ms = int(round(atraso * 1000))
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(primeira), "-i", str(segunda),
                    "-filter_complex", f"[1:a]adelay={ms}:all=1[b];[0:a][b]amix=inputs=2:normalize=0:duration=longest[a]",
                    "-map", "[a]", "-ar", "44100", "-ac", "1", str(saida)], check=True)
