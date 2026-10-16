from flask import Flask

app = Flask(__name__)

@app.route('/')
def hello():
    return "Привет, дотер! Скоро здесь будет тиндер для дотеров"

if __name__ == '__main__':
    app.run(debug=True)