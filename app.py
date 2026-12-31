"""Dashboard Risiko Dropout Mahasiswa | UAS Visualisasi Data
Menjalankan: streamlit run app.py
Berkas dataset_hasil_preprocessing.csv harus berada di folder yang sama."""
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

st.set_page_config(page_title='Dashboard Dropout Mahasiswa', page_icon='🎓', layout='wide')

WARNA = {'Dropout': '#eb6834', 'Graduate': '#2a78d6'}
LABEL_USIA = ['17–20', '21–25', '26–30', '31–40', '>40']


@st.cache_data
def muat_data():
    berkas = Path(__file__).parent / 'dataset_hasil_preprocessing.csv'
    return pd.read_csv(berkas, encoding='utf-8-sig')


def persen(x, desimal=1):
    """Menulis angka persen dengan koma desimal."""
    return '–' if pd.isna(x) else f'{x:.{desimal}f}%'.replace('.', ',')


def ribuan(n):
    return f'{n:,}'.replace(',', '.')


def tingkat(d, kolom):
    """Menghitung tingkat dropout per kategori."""
    t = d.groupby(kolom)['dropout'].agg(jumlah='size', dropout='sum').reset_index()
    t['tingkat'] = t['dropout'] / t['jumlah'] * 100
    return t


def rapikan(fig, tinggi=360):
    fig.update_layout(template='plotly_white', separators=',.', height=tinggi, margin=dict(l=10, r=10, t=50, b=10),
                      legend=dict(orientation='h', y=1.02, yanchor='bottom', x=1, xanchor='right', title=''))
    return fig


data = muat_data()

# ---------- FILTER ----------
st.sidebar.header('Filter data')
f_prodi = st.sidebar.selectbox('Program studi', ['Semua'] + sorted(data['program_studi'].unique()))
f_jk = st.sidebar.radio('Jenis kelamin', ['Semua', 'Perempuan', 'Laki-laki'], horizontal=True)
f_biaya = st.sidebar.multiselect('Status biaya kuliah', ['Lancar', 'Menunggak'], default=['Lancar', 'Menunggak'])
f_beasiswa = st.sidebar.multiselect('Beasiswa', ['Penerima beasiswa', 'Bukan penerima'],
                                    default=['Penerima beasiswa', 'Bukan penerima'])
f_usia = st.sidebar.slider('Usia saat mendaftar', int(data['usia'].min()), int(data['usia'].max()),
                           (int(data['usia'].min()), int(data['usia'].max())))

d = data[data['usia'].between(*f_usia) & data['biaya_kuliah'].isin(f_biaya) & data['beasiswa'].isin(f_beasiswa)]
if f_prodi != 'Semua':
    d = d[d['program_studi'] == f_prodi]
if f_jk != 'Semua':
    d = d[d['jenis_kelamin'] == f_jk]

# ---------- JUDUL ----------
st.title('Dashboard Risiko Dropout Mahasiswa')
st.caption('Data: Predict Students’ Dropout and Academic Success (Realinho dkk., UCI), satu perguruan tinggi di Portugal. '
           'Mahasiswa yang masih aktif tidak disertakan.')

if d.empty:
    st.warning('Tidak ada mahasiswa yang sesuai dengan filter. Ubah pilihan di panel kiri.')
    st.stop()

smt = d.dropna(subset=['persen_lulus_s1', 'nilai_s1', 'nilai_s2'])   # mahasiswa dengan data semester tercatat
rata_semua = data['dropout'].mean() * 100
rata = d['dropout'].mean() * 100

# ---------- KPI ----------
k1, k2, k3, k4 = st.columns(4)
k1.metric('Jumlah mahasiswa', ribuan(len(d)))
k2.metric('Tingkat dropout', persen(rata),
          f'{rata - rata_semua:+.1f} poin dari keseluruhan'.replace('.', ',') if len(d) < len(data) else None,
          delta_color='inverse')
k3.metric('Mata kuliah lulus semester 1', persen(smt['persen_lulus_s1'].mean()))
k4.metric('Menunggak biaya kuliah', persen((d['biaya_kuliah'] == 'Menunggak').mean() * 100))

# ---------- BARIS 1 ----------
a, b = st.columns([1, 1.5])
with a:
    j = d['status'].value_counts().sort_index(ascending=False).reset_index()
    fig = px.pie(j, names='status', values='count', hole=0.62, color='status', color_discrete_map=WARNA,
                 title='Proporsi status akhir')
    fig.update_traces(textinfo='label+percent', textposition='outside', sort=False, marker_line=dict(color='white', width=2),
                      hovertemplate='%{label}: %{value} mahasiswa (%{percent})<extra></extra>')
    fig = rapikan(fig)
    fig.update_layout(showlegend=False, margin=dict(l=70, r=70, t=60, b=40))
    st.plotly_chart(fig, width='stretch')
with b:
    pilihan = {'Status biaya kuliah': 'biaya_kuliah', 'Beasiswa': 'beasiswa', 'Utang': 'utang',
               'Kelompok usia': 'kelompok_usia', 'Jenis kelamin': 'jenis_kelamin', 'Program studi': 'program_studi'}
    faktor = st.selectbox('Bandingkan tingkat dropout menurut', list(pilihan))
    kol = pilihan[faktor]
    t = tingkat(d, kol)
    t = t.set_index(kol).reindex([u for u in LABEL_USIA if u in set(t[kol])]).reset_index() \
        if kol == 'kelompok_usia' else t.sort_values('tingkat', ascending=False)
    fig = px.bar(t, x=kol, y='tingkat', custom_data=['jumlah', 'dropout'], title=f'Tingkat dropout menurut {faktor.lower()}',
                 labels={kol: '', 'tingkat': 'Tingkat dropout (%)'})
    fig.update_traces(marker_color=WARNA['Dropout'], texttemplate='%{y:.0f}%', textposition='auto',
                      insidetextanchor='end', textfont_size=14,
                      hovertemplate='%{x}<br>Tingkat dropout: %{y:.1f}%<br>%{customdata[1]} dari %{customdata[0]} mahasiswa<extra></extra>')
    fig.add_hline(y=rata, line_dash='dash', line_color='#52514e', annotation_text='rata-rata', annotation_position='top right')
    fig.update_yaxes(range=[0, 112])
    st.plotly_chart(rapikan(fig, 300), width='stretch')

# ---------- BARIS 2 ----------
a, b = st.columns(2)
if smt.empty:
    st.info('Data semester tidak tercatat untuk pilihan ini, sehingga grafik performa akademik tidak ditampilkan.')
else:
    with a:
        g = smt.assign(mk=smt['mk_lulus_s1'].clip(upper=8)).groupby('mk')['dropout'].agg(['size', 'mean']).reset_index()
        g['mean'] *= 100
        fig = px.line(g, x='mk', y='mean', markers=True, custom_data=['size'], title='Tingkat dropout menurut hasil semester 1',
                      labels={'mk': 'Jumlah mata kuliah lulus di semester 1', 'mean': 'Tingkat dropout (%)'})
        fig.update_traces(line=dict(color=WARNA['Dropout'], width=2.5), marker_size=9,
                          hovertemplate='Lulus %{x} mata kuliah<br>Tingkat dropout: %{y:.1f}%<br>n = %{customdata[0]}<extra></extra>')
        fig.update_xaxes(tickvals=list(range(9)), ticktext=[*map(str, range(8)), '8+'])
        fig.update_yaxes(range=[0, 108])
        st.plotly_chart(rapikan(fig), width='stretch')
    with b:
        fig = px.scatter(smt, x='nilai_s1', y='nilai_s2', color='status', color_discrete_map=WARNA, opacity=0.45,
                         hover_data=['program_studi', 'usia', 'biaya_kuliah', 'beasiswa'], title='Nilai semester 1 dan semester 2',
                         labels={'nilai_s1': 'Nilai semester 1 (0–20)', 'nilai_s2': 'Nilai semester 2 (0–20)', 'status': 'Status',
                                 'program_studi': 'Program studi', 'usia': 'Usia', 'biaya_kuliah': 'Biaya kuliah', 'beasiswa': 'Beasiswa'})
        st.plotly_chart(rapikan(fig), width='stretch')

# ---------- BARIS 3 ----------
a, b = st.columns(2)
with a:
    ukuran = st.selectbox('Distribusi', ['Usia saat mendaftar', 'Nilai masuk'])
    kol, lebar, awal, akhir = ('usia', 2, 16, 72) if ukuran == 'Usia saat mendaftar' else ('nilai_masuk', 5, 95, 195)
    fig = px.histogram(d, x=kol, facet_row='status', color='status', color_discrete_map=WARNA, histnorm='percent',
                       category_orders={'status': ['Dropout', 'Graduate']}, title=f'Distribusi {ukuran.lower()}',
                       labels={kol: ukuran, 'status': 'Status'})
    fig.update_traces(xbins=dict(start=awal, end=akhir, size=lebar), marker_line=dict(color='white', width=1),
                      hovertemplate='%{x}: %{y:.1f}% mahasiswa<extra></extra>')
    fig.update_yaxes(title='% mahasiswa')
    fig.for_each_annotation(lambda t: t.update(text=t.text.split('=')[-1]))
    fig = rapikan(fig, 400)
    fig.update_layout(showlegend=False)
    st.plotly_chart(fig, width='stretch')
with b:
    st.subheader('Insight utama')
    poin = []
    if d['biaya_kuliah'].nunique() == 2:
        t = tingkat(d, 'biaya_kuliah').set_index('biaya_kuliah')['tingkat']
        poin.append(f"**Biaya kuliah:** tingkat dropout {persen(t['Menunggak'])} pada mahasiswa yang menunggak dan {persen(t['Lancar'])} pada yang lancar.")
    if d['beasiswa'].nunique() == 2:
        t = tingkat(d, 'beasiswa').set_index('beasiswa')['tingkat']
        poin.append(f"**Beasiswa:** tingkat dropout {persen(t['Penerima beasiswa'])} pada penerima dan {persen(t['Bukan penerima'])} pada bukan penerima.")
    rendah = smt[smt['persen_lulus_s1'] <= 50]
    if len(rendah):
        poin.append(f"**Hasil semester 1:** {ribuan(len(rendah))} mahasiswa lulus paling banyak separuh mata kuliahnya, "
                    f"dan {persen(rendah['dropout'].mean() * 100)} di antaranya dropout.")
    for p in poin:
        st.markdown('- ' + p)
    if len(d) < 30:
        st.warning(f'Hanya {len(d)} mahasiswa pada pilihan ini. Hasilnya belum cukup kuat untuk disimpulkan.')
    st.info('**Rekomendasi:** pantau mahasiswa sejak akhir semester 1. Prioritaskan yang lulus paling banyak separuh '
            'mata kuliahnya atau menunggak biaya kuliah untuk pendampingan akademik dan bantuan finansial.')
    st.caption('Insight dihitung ulang mengikuti filter. Hubungan yang terlihat bukan bukti sebab-akibat.')

with st.expander('Lihat data'):
    st.dataframe(d, width='stretch', hide_index=True)
    st.download_button('Unduh data terfilter (CSV)', d.to_csv(index=False).encode('utf-8-sig'), 'data_terfilter.csv', 'text/csv')
