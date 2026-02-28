from flask import Flask, render_template, request
from markupsafe import Markup
import numpy as np
import pandas as pd
from utils.fertilizer import fertilizer_dic
import requests
import config

app = Flask(__name__)

def weather_fetch(city_name):
    """Fetch temperature and humidity for a city"""
    api_key = config.weather_api_key
    base_url = "http://api.openweathermap.org/data/2.5/weather?"
    
    try:
        complete_url = base_url + "appid=" + api_key + "&q=" + city_name
        response = requests.get(complete_url)
        x = response.json()
        
        if x.get("cod") != "404":
            y = x.get("main", {})
            temperature = round((y.get("temp", 273.15) - 273.15), 2)
            humidity = y.get("humidity", 60)
            return temperature, humidity
    except:
        pass
    return None

@app.route('/')
def home():
    return render_template('index.html', title='Smart Crop Management System - Home')

@app.route('/crop-recommend')
def crop_recommend():
    return render_template('crop.html', title='Smart Crop Management System - Crop Recommendation')

@app.route('/fertilizer')
def fertilizer_recommendation():
    return render_template('fertilizer.html', title='Smart Crop Management System - Fertilizer Suggestion')

def recommend_crop(N, P, K, ph, rainfall, temperature, humidity):
    """Recommend crop based on soil and weather conditions"""
    df = pd.read_csv('Data/fertilizer.csv')
    
    crop_scores = {}
    
    for idx, row in df.iterrows():
        crop = row['Crop']
        n_req = row['N']
        p_req = row['P']
        k_req = row['K']
        ph_req = row['pH']
        
        # Calculate nutrient match score (closer to requirement is better)
        n_score = max(0, 100 - abs(N - n_req) * 0.5)
        p_score = max(0, 100 - abs(P - p_req) * 0.5)
        k_score = max(0, 100 - abs(K - k_req) * 0.5)
        ph_score = max(0, 100 - abs(ph - ph_req) * 20)
        
        # Climate factors
        temp_score = 100
        rainfall_score = 100
        
        # Simple climate matching based on crop type
        if crop in ['rice', 'mung bean', 'watermelon']:
            temp_score = 100 if 20 <= temperature <= 35 else 60
            rainfall_score = 100 if rainfall >= 50 else 70
        elif crop in ['wheat', 'chickpea']:
            temp_score = 100 if 15 <= temperature <= 28 else 60
            rainfall_score = 100 if 50 <= rainfall <= 150 else 70
        elif crop in ['apple', 'banana', 'mango']:
            temp_score = 100 if 20 <= temperature <= 30 else 70
            rainfall_score = 100 if 50 <= rainfall <= 100 else 75
        
        # Composite score
        nutrient_score = (n_score + p_score + k_score + ph_score) / 4
        climate_score = (temp_score + rainfall_score) / 2
        overall_score = (nutrient_score * 0.7) + (climate_score * 0.3)
        
        crop_scores[crop] = overall_score
    
    # Return top 3 recommendations
    top_crops = sorted(crop_scores.items(), key=lambda x: x[1], reverse=True)[:3]
    best_crop = top_crops[0][0].capitalize() if top_crops else "Mixed Vegetables"
    
    return best_crop

@app.route('/crop-predict', methods=['POST'])
def crop_prediction():
    title = 'Smart Crop Management System - Crop Recommendation'
    
    try:
        N = int(request.form.get('nitrogen', 0))
        P = int(request.form.get('phosphorous', 0))
        K = int(request.form.get('pottasium', 0))
        ph = float(request.form.get('ph', 6.5))
        rainfall = float(request.form.get('rainfall', 100))
        city = request.form.get('city', 'Unknown')
        
        weather = weather_fetch(city)
        
        if weather:
            temperature, humidity = weather
            crop = recommend_crop(N, P, K, ph, rainfall, temperature, humidity)
            return render_template('crop-result.html', prediction=crop, title=title)
        else:
            return render_template('try_again.html', title=title)
    except Exception as e:
        return render_template('try_again.html', title=title)

@app.route('/fertilizer-predict', methods=['POST'])
def fert_recommend():
    title = 'Smart Crop Management System - Fertilizer Suggestion'
    
    try:
        crop_name = str(request.form.get('cropname', 'rice'))
        N = int(request.form.get('nitrogen', 0))
        P = int(request.form.get('phosphorous', 0))
        K = int(request.form.get('pottasium', 0))
        
        df = pd.read_csv('Data/fertilizer.csv')
        
        crop_data = df[df['Crop'] == crop_name]
        if len(crop_data) == 0:
            return render_template('fertilizer-result.html', 
                                 recommendation='Crop not found in database', title=title)
        
        nr = crop_data['N'].iloc[0]
        pr = crop_data['P'].iloc[0]
        kr = crop_data['K'].iloc[0]
        
        n = nr - N
        p = pr - P
        k = kr - K
        
        temp = {abs(n): "N", abs(p): "P", abs(k): "K"}
        max_value = temp.get(max(temp.keys()), "N")
        
        if max_value == "N":
            key = 'NHigh' if n < 0 else "Nlow"
        elif max_value == "P":
            key = 'PHigh' if p < 0 else "Plow"
        else:
            key = 'KHigh' if k < 0 else "Klow"
        
        recommendation = fertilizer_dic.get(key, {})
        response = f"<h3>{recommendation.get('name', 'Unknown')}</h3><p>{recommendation.get('recommendation', 'Adjust fertilizer')}</p>"
        
        return render_template('fertilizer-result.html', recommendation=Markup(response), title=title)
    except Exception as e:
        return render_template('fertilizer-result.html', 
                             recommendation=f'Error: {str(e)}', title=title)

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=False)
